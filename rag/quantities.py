"""Sum only unambiguous, explicitly counted items from verified service_parts fields."""
from collections import Counter
import re
import unicodedata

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
_COUNT = re.compile(
    r"(?P<part>.+?)(?:\s+:?\s*|:\s*)(?P<n>[0-9]{1,9})\s*"
    r"(?P<unit>개|EA|롤|세트|SET|장|쌍)\Z", re.IGNORECASE
)
_NESTED_COUNT = re.compile(r"[0-9]\s*(?:개|ea|롤|세트|set|장|쌍|박스|팩|통|봉|병)", re.IGNORECASE)
# A later clause can qualify an earlier amount in the same cell.
_QUALIFIED_CELL = re.compile(
    r"예정|예비|반납|반품|잔량|그\s*중|중에서|포함|제외|재고|미사용|미확정|요청|예상|"
    r"필요량|필요\s*수량|청구|추정|대신|소계|합계|총계|"
    r"(?:^|[\s;,，；])(?:총합?|합|계)(?:\s*수량)?\s*[:：]?\s*[0-9]|"
    r"(?:사용|작업|교체|정비|장착|출고|입고)\s*(?:전후|전|후)(?=[\s:：,;0-9]|$)|"
    r"(?:차량|장비|작업|세트|박스|묶음|개|대|회|명|일|시간|미터|[a-z]+)\s*당",
    re.IGNORECASE,
)
_AMBIGUOUS_ITEM = re.compile(r"[~*/+=→]|(?:\d|\s)[-–×x]\s+\d|내지|또는|포장|입수|구성|세트당|개당|박스당|"
    r"묶음당|이상|이하|최대|최소|미만|각각|(?:^|\s)(?:약|각)\s*\d")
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


def _count_item(item: str) -> tuple[int, str] | None:
    text = unicodedata.normalize("NFKC", item).strip()
    match = _COUNT.fullmatch(text)
    if not match or _AMBIGUOUS_ITEM.search(text):
        return None
    name = match["part"]
    if name.rstrip().endswith(("-", "–", ".", "×", "*")) or name.strip(" :") in {"총", "수량", "부품", "소요 수량"}:
        return None
    if _NESTED_COUNT.search(name) or not re.search(r"[가-힣]|[a-zA-Z]{2}", name):
        return None
    unit = match["unit"].upper()
    return int(match["n"]), unit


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
        # Do not split a numeric thousands separator or interpret packaging,
        # planned/returned quantities, or arithmetic expressions as consumption.
        qualified = _QUALIFIED_CELL.search(value)
        items = [value] if qualified else re.split(r"[\n;；]|(?<!\d)[,，]|[,，](?!\d)", value)
        entries = [item.strip() for item in items if item.strip()] or [value]
        for item in entries:
            count = None if qualified else _count_item(item)
            if count is None:
                lines.append(f"- {literal_value(item)} · 수량 미확인")
                incomplete = True
            else:
                number, unit = count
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
