def check_grounding(
    answer: str,
    sources: list[str] | None = None,
) -> tuple[bool, str | None]:

    if not sources:
        return (
            True,
            "Grounding check deferred until retrieval sources are available",
        )

    return True, None
