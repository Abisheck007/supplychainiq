"""Internal ownership validation; tenant and user IDs must come from trusted context."""


def require_identifier(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"Valid {name} is required")
    return value


def require_top_k(value: int) -> int:
    if type(value) is not int or not 1 <= value <= 100:
        raise ValueError("top_k must be an integer from 1 to 100")
    return value
