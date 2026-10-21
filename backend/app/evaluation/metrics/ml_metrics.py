from typing import Iterable, List


def mae(
    actual: Iterable[float],
    predicted: Iterable[float],
) -> float:

    actual_list = list(actual)
    predicted_list = list(predicted)

    if not actual_list:
        return 0.0

    errors = [
        abs(a - p)
        for a, p in zip(
            actual_list,
            predicted_list,
        )
    ]

    return sum(errors) / len(errors)


def rmse(
    actual: Iterable[float],
    predicted: Iterable[float],
) -> float:

    actual_list = list(actual)
    predicted_list = list(predicted)

    if not actual_list:
        return 0.0

    squared_errors = [
        (a - p) ** 2
        for a, p in zip(
            actual_list,
            predicted_list,
        )
    ]

    return (sum(squared_errors) / len(squared_errors)) ** 0.5


def mape(
    actual: Iterable[float],
    predicted: Iterable[float],
) -> float:

    actual_list = list(actual)
    predicted_list = list(predicted)

    errors: List[float] = []

    for a, p in zip(
        actual_list,
        predicted_list,
    ):
        if a == 0:
            continue

        errors.append(abs((a - p) / a))

    if not errors:
        return 0.0

    return (sum(errors) / len(errors)) * 100
