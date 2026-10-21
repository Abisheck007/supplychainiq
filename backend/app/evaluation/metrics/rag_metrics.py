from typing import Any, Dict, List


def calculate_groundedness(
    answer: str,
    contexts: List[str],
) -> float:

    if not answer or not contexts:
        return 0.0

    answer_words = set(answer.lower().split())

    context_words = set()

    for context in contexts:
        context_words.update(str(context).lower().split())

    if not answer_words:
        return 0.0

    overlap = answer_words.intersection(context_words)

    return round(
        len(overlap) / len(answer_words),
        4,
    )


def calculate_context_relevance(
    query: str,
    contexts: List[str],
) -> float:

    if not query or not contexts:
        return 0.0

    query_words = set(query.lower().split())

    if not query_words:
        return 0.0

    scores = []

    for context in contexts:

        context_words = set(str(context).lower().split())

        overlap = query_words.intersection(context_words)

        scores.append(len(overlap) / len(query_words))

    return round(
        sum(scores) / len(scores),
        4,
    )


def rag_quality_score(
    query: str,
    answer: str,
    contexts: List[str],
) -> Dict[str, Any]:

    groundedness = calculate_groundedness(
        answer,
        contexts,
    )

    relevance = calculate_context_relevance(
        query,
        contexts,
    )

    score = groundedness * 0.6 + relevance * 0.4

    return {
        "groundedness": groundedness,
        "context_relevance": relevance,
        "score": round(score, 4),
    }
