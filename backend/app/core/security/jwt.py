from datetime import datetime, timedelta, timezone
import math

from jose import JWTError, jwt

from app.config import settings


def create_access_token(
    subject: str,
    tenant_id: str,
    role: str,
) -> str:

    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )

    payload = {
        "sub": subject,
        "tenant_id": tenant_id,
        "role": role,
        "exp": expire,
    }

    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> dict:

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require_exp": True, "require_sub": True},
        )
        # The existing token format includes these claims. Do not infer a
        # missing tenant or role, and do not accept objects as Mongo selectors.
        for claim in ("sub", "tenant_id", "role"):
            value = payload.get(claim)
            if (
                not isinstance(value, str)
                or not value.strip()
                or value != value.strip()
            ):
                raise ValueError("Invalid authentication token")
        expiry = payload.get("exp")
        if (
            type(expiry) not in (int, float)
            or not math.isfinite(expiry)
            or expiry <= datetime.now(timezone.utc).timestamp()
        ):
            raise ValueError("Invalid or expired access token")
        return payload

    except (JWTError, ValueError, TypeError, OverflowError) as exc:
        raise ValueError("Invalid or expired access token") from exc
