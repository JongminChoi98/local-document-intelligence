import logging
from time import perf_counter

from llm.ollama import generate_answer
from llm.settings import GenerationSettings
from rag.pipeline import ask
from retrieval.hybrid import normalize, requested_ids
from vector_store.chroma import get_collection


logger = logging.getLogger(__name__)


MAX_HISTORY_MESSAGES = 6
MAX_MESSAGE_LENGTH = 1200

REWRITE_PROMPT = """
당신은 차량 A/S 정비 기록 검색을 위한 질문 재구성 시스템입니다.

이전 대화와 현재 질문을 참고하여 현재 질문을
독립적으로 이해할 수 있는 검색 질문으로 변환하세요.

규칙:
1. 질문에 답변하지 마세요.
2. 재구성된 질문만 출력하세요.
3. 이전 대화에서 필요한 차량명, 고객명, 문서번호를 보완하세요.
4. 새로운 사실을 임의로 추가하지 마세요.
5. 현재 질문이 독립적이라면 그대로 반환하세요.
6. 이전 답변은 문맥 파악에만 사용하세요.
   이전 AI 답변을 검증된 정비 사실로 간주하지 마세요.
7. 사용자의 원래 질문 의도와 질문 범위를 유지하세요.
8. 추정, 의심, 가능성 및 미확인 표현을 확정된 사실로 변경하지 마세요.
9. 차량명, 문서번호, 부품명 및 기술 용어를 임의로 변형하지 마세요.
10. 현재 질문에 없는 원인이나 인과관계를 추가하지 마세요.
11. 한국어로 작성하세요.

재구성 예시:

이전 질문: 테스트 차량 2호의 고장 원인은 뭐야?
이전 답변: 접촉저항 증가로 추정됩니다.
현재 질문: 그러면 어떤 부품을 사용했어?

올바른 재구성:
테스트 차량 2호의 정비에 사용된 부품은 무엇인가?

잘못된 재구성:
접촉저항 증가로 고장 난 테스트 차량 2호에 사용된 부품은 무엇인가?

이전 대화의 추정 원인을 확정된 사실로 바꾸거나
현재 질문에 불필요하게 포함하지 마세요.
""".strip()


def rewrite_question(
    question: str,
    history: list[dict],
    settings: GenerationSettings = GenerationSettings(),
) -> str:
    if not history:
        return question

    history_lines = []

    for message in history[-MAX_HISTORY_MESSAGES:]:
        role = message["role"]

        if role == "user":
            content = message["content"]

        elif role == "assistant":
            content = message["result"]["answer"]

        else:
            continue

        history_lines.append(
            f"{role}: {content[:MAX_MESSAGE_LENGTH]}"
        )

    if not history_lines:
        return question

    history_text = "\n".join(history_lines)

    messages = [
        {
            "role": "system",
            "content": REWRITE_PROMPT,
        },
        {
            "role": "user",
            "content": (
                f"이전 대화:\n{history_text}\n\n"
                f"현재 질문:\n{question}"
            ),
        },
    ]

    result = generate_answer(messages, settings)

    rewritten = result["answer"].strip()

    if not rewritten:
        raise ValueError("Empty rewritten question.")

    if result.get("done_reason") == "length":
        raise ValueError("Truncated rewritten question.")

    return rewritten


def history_document_ids(history: list[dict], known_ids: list[str]) -> set[str]:
    ids = set()
    for message in history[-MAX_HISTORY_MESSAGES:]:
        if message["role"] == "user":
            text = message["content"][:MAX_MESSAGE_LENGTH]
            ids.update(requested_ids(text, known_ids))
        elif message["role"] == "assistant":
            ids.update(
                normalize(source["document_id"])
                for source in message["result"].get("sources", [])
            )
    return ids


def ask_conversation(
    question: str,
    history: list[dict],
    top_k: int = 3,
    settings: GenerationSettings = GenerationSettings(),
) -> dict:
    started = perf_counter()

    if not question.strip():
        raise ValueError("Question must not be empty.")

    if top_k < 1:
        raise ValueError("Invalid top_k.")

    rewrite_status = "success" if history else "not_needed"

    # Read IDs only when a rewrite might introduce or lose a document reference.
    known_ids = get_collection().get(include=[])["ids"] if history else []
    explicit = requested_ids(question, known_ids)

    try:
        rewritten = rewrite_question(
            question, history, settings
        )

        if history and rewritten != question:
            rewritten_ids = requested_ids(rewritten, known_ids)
            if explicit and rewritten_ids != explicit:
                raise ValueError("Rewriting changed explicit document IDs.")
            if not explicit and rewritten_ids:
                # A follow-up may refer to a prior user request or a retrieved source.
                # Free-form assistant prose alone is not evidence of a document ID.
                if not set(rewritten_ids).issubset(history_document_ids(history, known_ids)):
                    raise ValueError("Rewriting introduced an ungrounded document ID.")

    except Exception as error:
        logger.warning(
            "Query rewriting failed (%s).",
            type(error).__name__,
        )

        if explicit:
            rewritten = question
            rewrite_status = "fallback_original"

        else:
            return {
                "question": question,
                "rewritten_question": None,
                "rewrite_status": "clarification_required",
                "answer": (
                    "이전 대화의 문맥을 처리하지 못했습니다. "
                    "차량명 또는 문서번호를 포함하여 "
                    "질문을 다시 입력해 주세요."
                ),
                "sources": [],
                "rewrite_seconds": perf_counter() - started,
                "retrieval_seconds": 0.0,
                "generation_seconds": 0.0,
                "total_seconds": perf_counter() - started,
                "done_reason": None,
            }

    rewrite_seconds = perf_counter() - started

    result = ask(rewritten, top_k=top_k, settings=settings, original_question=question)
    result["rewrite_status"] = rewrite_status

    result["question"] = question
    result["rewritten_question"] = rewritten
    result["rewrite_seconds"] = rewrite_seconds
    result["total_seconds"] = perf_counter() - started

    return result
