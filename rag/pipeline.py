import argparse
from http.client import HTTPException
import json
from time import perf_counter

from llm.ollama import generate_answer, messages_fit
from llm.settings import GenerationSettings
from rag.evidence import (
    VERIFICATION_REASONS, field_request, literal_value, lookup_fields, render_fields,
    queried_work, render_lookup, requested_fields, verify_source,
)
from rag.quantities import calculation_kind, render_quantities
from retrieval.hybrid import normalize, requested_ids, retrieve_hybrid


_CALCULATION_SCOPE = (
    "계산할 문서번호를 지정해 주세요. 일반 검색의 반환 문서만으로 전체 기록의 수량을 확정할 수 없습니다."
)
_CALCULATION_LIMIT = (
    "이 조건의 계산은 지원하지 않습니다. 문서번호와 '사용 부품 수량 합계'를 지정하면 "
    "조치 부품에 명시된 정수 수량을 단위별로 확인할 수 있습니다."
)


def ask(
    question: str,
    top_k: int = 3,
    settings: GenerationSettings = GenerationSettings(),
    *,
    original_question: str | None = None,
) -> dict:
    started = perf_counter()
    retrieval = retrieve_hybrid(question, top_k, intent_query=original_question)
    retrieval_seconds = perf_counter() - started
    matches = retrieval.documents
    # Rewriting supplies search context; the user's current wording controls the
    # calculation scope and fields that the answer must include.
    current = question if original_question is None else original_question
    calculation = calculation_kind(current, matches)
    result = {
        "question": question, "retrieval_status": retrieval.status,
        "sources": [], "source_verification": [], "model": None, "done_reason": None,
        "prompt_tokens": 0, "completion_tokens": 0, "generation_seconds": 0.0,
        "retrieval_seconds": retrieval_seconds,
    }
    if retrieval.candidate_count:
        result["retrieval_coverage"] = {
            "candidates": retrieval.candidate_count, "selected": retrieval.selected_count,
            "returned": len(matches), "comparison": retrieval.comparison,
            "omitted_ids": list(retrieval.omitted_ids),
        }
    prefix = retrieval.scope_note
    if retrieval.omitted_ids:
        prefix += "\n\n제외된 문서번호: " + ", ".join(map(literal_value, retrieval.omitted_ids))
    if prefix:
        prefix += "\n\n"

    def finish(answer: str, mode: str, status: str | None = None) -> dict:
        if status is not None:
            result["retrieval_status"] = status
        result.update(answer=prefix + answer, answer_mode=mode, total_seconds=perf_counter() - started)
        return result

    if retrieval.notice:
        return finish(retrieval.notice, "notice")
    if not matches:
        if calculation and retrieval.status == "no_match":
            return finish(_CALCULATION_SCOPE, "calculation_notice", "calculation_limit")
        if retrieval.candidate_count:
            return finish(
                f"이번 검색 후보 {retrieval.candidate_count}건에서 관련 기록을 선별하지 못했습니다. "
                "다른 표현으로 검색하거나 문서번호를 지정해 확인해 주세요.",
                "notice",
            )
        return finish("검색할 후보 문서가 없습니다. 등록 문서 목록을 확인해 주세요.", "notice")

    documents, records, failures = [], [], []
    for doc in matches:
        check = verify_source(doc)
        doc_id = doc["document_id"]
        result["source_verification"].append({"document_id": doc_id, "status": check.status})
        if check.fields is None:
            failures.append(f"- {literal_value(doc_id)} · {VERIFICATION_REASONS[check.status]}")
            continue
        documents.append(doc)
        records.append(check.fields)
        result["sources"].append({
            "reference": f"[{len(documents)}]", "document_id": doc_id,
            "similarity": doc["similarity"], "source": doc["source"],
        })

    if failures:
        reasons = "\n".join(failures)
        if not documents:
            return finish(
                f"검색된 {len(matches)}개 문서의 원본을 검증할 수 없어 사실 조회와 계산을 보류했습니다.\n\n{reasons}",
                "verification_notice", "source_unverified",
            )
        listed = ", ".join(literal_value(doc["document_id"]) for doc in documents)
        prefix += (
            f"부분 결과입니다. 검색된 {len(matches)}개 중 {len(documents)}개 문서({listed})의 원본을 확인했습니다. "
            "요청 범위 전체에 대한 비교나 합계는 보류합니다.\n\n" + reasons + "\n\n"
        )
        result["retrieval_status"] = "partial_verification"

    required = requested_fields(current, matches)
    if calculation:
        explicit = requested_ids(current, [doc["document_id"] for doc in matches])
        scope_matches = retrieval.status == "exact" and explicit == [normalize(doc["document_id"]) for doc in matches]
        if calculation == "unsupported" or not scope_matches:
            reason = _CALCULATION_LIMIT if calculation == "unsupported" else _CALCULATION_SCOPE
            if required and retrieval.status == "exact":
                reason += "\n\n검증된 요청 필드:\n\n" + render_lookup(documents, records, required)
            return finish(reason, "calculation_notice", "calculation_limit")
        answer = render_quantities(documents, records, partial=bool(failures))
        return finish(
            answer + "\n\n불출량과 실제 사용량이 함께 적힌 경우 중복 합산될 수 있습니다. 원본 D20에서 사용량을 확인해 주세요.",
            "part_quantities",
        )

    direct = lookup_fields(current, matches) if retrieval.status == "exact" else []
    if direct:
        return finish(render_lookup(documents, records, direct), "direct_fields")

    work = queried_work(current)
    if work:
        required = list(dict.fromkeys([*required, "repair_action", "service_parts"]))
    messages, schema = field_request(question, documents, records)
    if not messages_fit(messages, settings):
        result["sources"] = []
        return finish(
            "검증된 근거 필드가 현재 컨텍스트 한도를 초과했습니다. 질문을 나누거나 Context Window를 늘려 주세요.",
            "notice", "context_limit",
        )
    try:
        generated = generate_answer(messages, settings, output_format=schema)
        result.update(
            model=generated["model"], prompt_tokens=generated["prompt_tokens"],
            completion_tokens=generated["completion_tokens"], generation_seconds=generated["total_seconds"],
            done_reason=generated["done_reason"],
        )
        if generated["done_reason"] != "stop":
            raise ValueError("Incomplete field selection.")
        answer = render_fields(documents, records, json.loads(generated["answer"]), required, work)
    except (ValueError, KeyError, TypeError, OSError, HTTPException):
        notice = "응답의 문서별 근거를 확인하지 못했습니다. 아래 참조 문서를 확인하거나 다시 질문해 주세요."
        if required:
            notice += "\n\n질문 조건 충족 여부는 미확인입니다. 검증된 요청 필드:\n\n"
            notice += render_lookup(documents, records, required)
        return finish(notice, "selected_fields", "incomplete_answer")
    return finish(answer, "selected_fields")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--top-k", type=int, default=3, help="Semantic return limit (up to 6 for case comparisons)")
    args = parser.parse_args()

    result = ask(args.question, args.top_k)

    print(f"\nQuestion:\n{result['question']}")
    print(f"\nAnswer:\n{result['answer']}")

    print("\nRetrieved sources:")

    for item in result["sources"]:
        print(f"{item['reference']} {item['document_id']}")
        if item["similarity"] is not None:
            print(f"    Similarity: {item['similarity']:.4f}")
        print(f"    File: {item['source']['file']}")
        print(f"    Sheet: {item['source']['sheet']}")

    print("\nPerformance:")
    print(f"Retrieval: {result['retrieval_seconds']:.2f}s")
    print(f"Generation: {result['generation_seconds']:.2f}s")
    print(f"Total: {result['total_seconds']:.2f}s")
    print(f"Prompt tokens: {result.get('prompt_tokens', 0)}")
    print(f"Completion tokens: {result.get('completion_tokens', 0)}")
    print(f"Done reason: {result['done_reason']}")


if __name__ == "__main__":
    main()
