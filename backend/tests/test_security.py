from app.core.config import Settings
from app.core.security import (
    TokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.models.user import User


def test_password_hash_round_trip() -> None:
    encoded = hash_password("Admin123!")

    assert encoded.startswith("pbkdf2_sha256$")
    assert verify_password("Admin123!", encoded) is True
    assert verify_password("wrong-password", encoded) is False


def test_access_token_contains_user_version() -> None:
    user = User(
        id=10,
        username="admin",
        role="admin",
        status=1,
        token_version=3,
        password_hash="unused",
    )
    settings = Settings(environment="testing")

    token, expires_in = create_access_token(user, settings)
    payload = decode_access_token(token, settings)

    assert payload["sub"] == "10"
    assert payload["ver"] == 3
    assert expires_in == settings.access_token_expire_minutes * 60


def test_invalid_access_token_is_rejected() -> None:
    settings = Settings(environment="testing")

    try:
        decode_access_token("not-a-token", settings)
    except TokenError:
        pass
    else:
        raise AssertionError("invalid token should be rejected")

