from app.core.security import create_token, decode_token, hash_password, verify_password


def test_password_hash_is_not_plaintext_and_verifies():
    hashed = hash_password("Password123!")
    assert hashed != "Password123!"
    assert verify_password("Password123!", hashed)
    assert not verify_password("wrong-password", hashed)


def test_access_token_roundtrip():
    token = create_token("user-1", "access")
    assert decode_token(token, "access") == "user-1"
