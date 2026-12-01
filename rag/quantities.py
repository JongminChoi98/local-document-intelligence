"""Sum only unambiguous, explicitly counted items from verified service_parts fields."""
from collections import Counter
import re

from rag.evidence import literal_value, mask_ids


# Closed request vocabulary: an unrecognized part, vehicle, date, operation or
# filter must never silently turn into a sum over every item in the documents.
_COUNT_INTENT = re.compile(
    r"수량|개수|갯수|몇\s*(?:개|장|롤|세트|쌍|대|건|ea)|"
    r"합계|총계|합산|총합|총량|더하|더해|합치|합쳐|합하|합해|모두\s*얼마|총\s*얼마|계산|"
    r"평균|통계|합산액|총액|총비용|총길이|총거리|총시간|비율|백분율|빈도|상관관계|최대|최소|최댓값|최솟값|중앙값|추세|얼마나\s*더|"
    r"\b(?:sum|total|count|average|median|statistics|how many)\b"
)
_REQUEST_TOKEN = re.compile(
    r"(?:사용수량이명시된|수량이기록된|명시된|기록된|사용한|사용된|사용|"
    r"조치부품|소요부품|부품|자재|사양|수량|개수|갯수|몇개|몇장|몇롤|몇세트|몇쌍|몇ea|얼마|"
    r"총합계|총수량|총합|합계|총계|합산|계산|더해|합쳐|합해|총|"
    r"문서별로|문서번호|문서에서|문서의|문서|두문서|각문서|이문서|모두|전부|각각|단위별로|원문대로|"
    r"알려줘|알려주세요|보여줘|써줘|구해줘|구해주세요|해주세요|해줘|해|줘|는|은|이|가|을|를|만|의|에서|"
    r"와|과|및|하고|에|했나요|했어|됐어|야|인가요|이야|[,.?!·/])"
)
_MISSING_NOTE = re.compile(r"(?:수량이없는|수량이미기록인)문서(?:는|도)?따로(?:적어|알려)(?:줘|주세요)[.!?]*$")
# D20 has no structured item or transaction fields. Only these full item names
# are eligible for a total. Unknown descriptions remain available as quotations.
_PART_NAMES = (
    "평와셔", "와셔", "볼트", "너트", "패킹", "클립", "핀", "고정핀", "걸림 핀",
    "나사", "고정 나사", "스프링", "부시", "베어링", "브래킷", "벨트", "필터",
    "램프", "LED 모듈", "릴레이", "미니 릴레이", "전력 릴레이", "퓨즈", "배터리",
    "전선", "배선", "하니스", "케이블", "동축 케이블", "케이블 타이", "단자",
    "커넥터", "압착 슬리브", "방수 슬리브", "열수축 튜브", "절연 테이프",
    "저항", "저항기", "구동 기판", "스위치", "도어 스위치", "센서", "온도 센서",
    "스피커", "에어 피팅", "실런트",
)
# Preserve distinct count units. A technical specification can describe an item
# on either side of its name but cannot occupy the terminal count slot.
_NAME = "|".join(re.escape(name).replace(r"\ ", " *") for name in _PART_NAMES)
_DECIMAL = r"[0-9]+(?:\.[0-9]+)?"
_SPEC = rf"(?:M{_DECIMAL}(?:[x×]{_DECIMAL})?|{_DECIMAL} *(?:mV|V|mA|A|Ah|kW|W|mm|cm|m|mL|L|옴|Ω))"
_ITEM = re.compile(
    rf"(?:{_SPEC} )*(?P<name>{_NAME})(?: {_SPEC})*"
    r"(?:(?: +| *: *)(?P<number>[0-9]{1,9}) *(?P<unit>개|EA|롤|세트|SET|장|쌍))?",
    re.IGNORECASE | re.ASCII,
)
# Fold full-width ASCII without turning superscripts or circled numbers into counts.
_WIDTH = str.maketrans({c + 0xFEE0: c for c in range(33, 127)})
_SEPARATOR = re.compile(r"[\n;；]|(?<!\d)[,，]|[,，](?!\d)")
_NO_PARTS = {"없음", "사용 없음", "사용 부품 없음", "부품 사용 없음", "부품 없음", "미사용"}


def calculation_kind(question: str, documents: list[dict]) -> str | None:
    # A single, contiguous ID list defines the operands. Scattered references
    # (for example "A and B, only A") are not an unambiguous calculation scope.
    marker = "\x00"
    masked = mask_ids(question, documents, marker)
    text = masked.replace(marker, " ")
    if not _COUNT_INTENT.search(text):
        return None
    if marker in masked:
        span = masked[masked.index(marker):masked.rindex(marker) + 1]
        if not re.fullmatch(r"\x00(?:(?:[\s,·/]|와|과|및|그리고|하고)*\x00)*", span):
            return "unsupported"
    compact = _MISSING_NOTE.sub("", "".join(text.split()))
    if re.search(r"부품|자재|수량|개수|갯수|몇개", compact) and not _REQUEST_TOKEN.sub("", compact):
        return "part_counts"
    return "unsupported"


def _read_parts(value: str) -> tuple[list[tuple[str, re.Match[str]]], str]:
    """Validate the complete cell before any of its counts can be accumulated."""
    entries = []
    names = set()
    for raw in _SEPARATOR.split(value):
        raw = raw.strip()
        if not raw:
            continue
        text = " ".join(raw.translate(_WIDTH).split())
        match = _ITEM.fullmatch(text)
        if match is None:
            return [], "업무 구분이나 미지원 표기가 있어 단순 사용 부품 목록으로 확인할 수 없습니다."
        name = match["name"].replace(" ", "").casefold()
        if name in names:
            return [], "같은 품목명이 반복되어 독립적인 사용 수량인지 확인할 수 없습니다."
        names.add(name)
        entries.append((raw, match))
    if not entries:
        return [], "품목명을 확인할 수 없습니다."
    return entries, ""


def render_quantities(documents: list[dict], records: list[dict], *, partial: bool) -> str:
    lines = ["계산 범위는 아래 문서의 조치 부품(D20)에 기재된 항목입니다."]
    totals = Counter()
    incomplete = partial
    for i, (doc, fields) in enumerate(zip(documents, records, strict=True), 1):
        lines.append(f"\n[{i}] {literal_value(doc['document_id'])}")
        value = fields.get("service_parts", "")
        if not value:
            lines.append("- 조치 부품 미기록 · 수량 미확인")
            incomplete = True
            continue
        if value in _NO_PARTS:
            lines.append(f"- {literal_value(value)}")
            continue
        entries, reason = _read_parts(value)
        if reason:
            lines.append(f"- 조치 부품 원문: {literal_value(value)}")
            lines.append(f"- 계산 보류 · {reason} 이 문서의 D20 전체를 합산에서 제외했습니다.")
            incomplete = True
            continue
        for item, match in entries:
            if match["number"] is None:
                lines.append(f"- {literal_value(item)} · 수량 미확인")
                incomplete = True
            else:
                number, unit = int(match["number"]), match["unit"].upper()
                lines.append(f"- {literal_value(item)} · 명시 수량 {number}{unit}")
                totals[unit] += number

    amounts = ", ".join(f"{number}{unit}" for unit, number in totals.items())
    if incomplete or len(totals) > 1:
        if totals:
            lines.append(f"\n단위별 확인 소계: {amounts}")
        if incomplete:
            lines.append("미확인 항목 또는 문서가 있어 전체 수량을 확정할 수 없습니다.")
        if len(totals) > 1:
            lines.append("단위가 달라 단위를 합친 총합을 산출하지 않았습니다.")
    elif totals:
        lines.append(f"\n명시 수량 합계: {amounts}")
    else:
        lines.append("\n확인한 문서에는 사용 부품이 없다고 기재되어 있습니다.")
    return "\n".join(lines)
