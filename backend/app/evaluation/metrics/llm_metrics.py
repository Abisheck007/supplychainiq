from typing import Any, Dict


def normalize_text(text: Any) -> str:
    if text is None:
        return ""

    return " ".join(str(text).lower().strip().split())


def exact_match_score(
    expected: Any,
    actual: Any,
) -> float:

    expected_text = normalize_text(expected)
    actual_text = normalize_text(actual)

    if not expected_text or not actual_text:
        return 0.0

    return 1.0 if expected_text == actual_text else 0.0


def token_overlap_score(
    expected: Any,
    actual: Any,
) -> float:

    expected_tokens = set(normalize_text(expected).split())

    actual_tokens = set(normalize_text(actual).split())

    if not expected_tokens:
        return 0.0

    intersection = expected_tokens.intersection(actual_tokens)

    return len(intersection) / len(expected_tokens)


def answer_quality_score(
    expected: Any,
    actual: Any,
) -> Dict[str, float]:

    exact = exact_match_score(
        expected,
        actual,
    )

    overlap = token_overlap_score(
        expected,
        actual,
    )

    score = exact * 0.6 + overlap * 0.4

    return {
        "exact_match": round(exact, 4),
        "token_overlap": round(overlap, 4),
        "score": round(score, 4),
    }
