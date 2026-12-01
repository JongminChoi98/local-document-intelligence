import argparse
from dataclasses import dataclass
import logging
import re
import unicodedata

from retrieval.relevance import SelectionError, select_relevant
from retrieval.search import search_documents, source_reference
from vector_store.chroma import get_collection


logger = logging.getLogger(__name__)

RRF_K = 60
CANDIDATE_COUNT = 6
MAX_EXPLICIT_DOCUMENTS = 6

DOCUMENT_ID_PATTERN = re.compile(
    r"(?<![a-z0-9-])"
    r"(?:kas-\d{6}-\d+|test-as-\d+)"
    r"(?![a-z0-9-])"
)

STOP_WORDS = {
    "알려줘", "설명해", "찾아줘",
    "정리해", "비교해", "무엇인가",
    "뭐야", "해주세요", "문서",
}


def normalize(text: str) -> str:
    return unicodedata.normalize(
        "NFKC", text
    ).casefold()


def tokenize(text: str) -> set[str]:
    tokens = re.findall(
        r"[a-z0-9]+(?:-[a-z0-9]+)*|[가-힣]+",
        normalize(text),
    )

    return {
        token
        for token in tokens
        if len(token) >= 2
        and token not in STOP_WORDS
    }


def keyword_score(query: str, text: str) -> int:
    tokens = tokenize(query)
    content = normalize(text)

    return sum(
        token in content
        for token in tokens
    )


def requested_ids(query: str, known_ids: list[str]) -> list[str]:
    """Supported ID formats plus literal IDs already present in older collections."""
    text = normalize(query)
    positions = {}
    for match in DOCUMENT_ID_PATTERN.finditer(text):
        positions.setdefault(match.group(), match.start())
    for document_id in known_ids:
        key = normalize(document_id)
        if key in positions or key not in text:
            continue
        match = re.search(r"(?<![a-z0-9-])" + re.escape(key) + r"(?![a-z0-9-])", text)
        if match:
            positions[key] = match.start()
    return sorted(positions, key=positions.get)


@dataclass
class RetrievalResult:
    documents: list[dict]
    status: str
    notice: str = ""


def retrieve_exact(collection, requested: list[str], known_ids: list[str]) -> RetrievalResult:
    if len(requested) > MAX_EXPLICIT_DOCUMENTS:
        return RetrievalResult(
            [], "too_many_ids",
            f"문서번호를 {len(requested)}개 지정했습니다. 한 번에 최대 "
            f"{MAX_EXPLICIT_DOCUMENTS}개까지 비교할 수 있습니다. 질문을 나누어 주세요.",
        )

    matches = {}
    for document_id in known_ids:
        key = normalize(document_id)
        if key not in requested:
            continue
        if key in matches:
            return RetrievalResult(
                [], "ambiguous_id",
                f"같은 표기로 인식되는 문서번호가 여러 개입니다. 등록 기록을 확인해 주세요 ({key}).",
            )
        matches[key] = document_id

    ids = [matches[key] for key in requested if key in matches]
    result = collection.get(ids=ids, include=["documents", "metadatas"]) if ids else {}
    records = {
        document_id: {
            "document_id": document_id,
            "text": content,
            "source": source_reference(metadata),
            "similarity": None,
            "exact_id_match": True,
        }
        for document_id, content, metadata in zip(
            result.get("ids", []), result.get("documents", []), result.get("metadatas", [])
        )
    }
    missing = [key for key in requested if matches.get(key) not in records]
    if missing:
        return RetrievalResult(
            [], "missing_ids",
            "요청한 문서번호를 찾을 수 없어 답변을 생성하지 않았습니다. "
            + "확인할 번호: " + ", ".join(missing),
        )
    return RetrievalResult([records[key] for key in ids], "exact")


def rank_candidates(query: str, count: int) -> list[dict]:
    documents = search_documents(query, top_k=count)
    for rank, document in enumerate(documents, start=1):
        document["dense_rank"] = rank
        document["keyword_score"] = keyword_score(
            query,
            document["text"],
        )

        document["exact_id_match"] = False

    keyword_scores = sorted(
        {
            doc["keyword_score"]
            for doc in documents
            if doc["keyword_score"] > 0
        },
        reverse=True,
    )

    keyword_ranks = {
        score: rank
        for rank, score in enumerate(
            keyword_scores, start=1
        )
    }

    for document in documents:
        score = 1 / (
            RRF_K + document["dense_rank"]
        )

        keyword_rank = keyword_ranks.get(
            document["keyword_score"]
        )

        if keyword_rank is not None:
            score += 1 / (RRF_K + keyword_rank)

        document["keyword_rank"] = keyword_rank
        document["hybrid_score"] = score

    documents.sort(
        key=lambda doc: (
            doc["hybrid_score"],
            doc["similarity"],
        ),
        reverse=True,
    )

    return documents


def retrieve_hybrid(query: str, top_k: int = 3) -> RetrievalResult:
    if not query.strip():
        raise ValueError("Query must not be empty.")
    if top_k < 1:
        raise ValueError("Invalid top_k.")

    collection = get_collection()
    known_ids = collection.get(include=[])["ids"]
    requested = requested_ids(query, known_ids)
    if requested:
        return retrieve_exact(collection, requested, known_ids)
    if not known_ids:
        return RetrievalResult([], "no_match")

    ranked = rank_candidates(query, len(known_ids))
    # Bound each classification call even for CLI callers requesting more than six.
    window = ranked[:max(CANDIDATE_COUNT, top_k)]
    selected = []
    try:
        for offset in range(0, len(window), CANDIDATE_COUNT):
            selected.extend(select_relevant(query, window[offset:offset + CANDIDATE_COUNT]))
    except SelectionError as error:
        logger.warning("Document selection failed: %s", error)
        return RetrievalResult(
            [], "selection_unavailable",
            "검색 후보의 관련성을 확인하지 못했습니다. 질문을 더 구체화하거나 "
            "문서번호를 지정해 다시 시도해 주세요.",
        )
    return RetrievalResult(selected[:top_k], "selected" if selected else "no_match")


def search_hybrid(query: str, top_k: int = 3) -> list[dict]:
    return retrieve_hybrid(query, top_k).documents


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("query")
    parser.add_argument("--top-k", type=int, default=3)
    args = parser.parse_args()

    result = retrieve_hybrid(args.query, args.top_k)
    if result.notice:
        print(result.notice)

    for rank, document in enumerate(result.documents, start=1):
        print(f"\nRank: {rank}")
        print(f"Document: {document['document_id']}")
        if document["exact_id_match"]:
            print("Exact document ID match")
            continue
        print(f"Dense rank: {document['dense_rank']}")
        print(f"Similarity: {document['similarity']:.4f}")
        print(f"Keyword score: {document['keyword_score']}")
        print(f"Keyword rank: {document['keyword_rank']}")
        print(f"Hybrid score: {document['hybrid_score']:.6f}")
        print(f"Exact ID match: {document['exact_id_match']}")


if __name__ == "__main__":
    main()
