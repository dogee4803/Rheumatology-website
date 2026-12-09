import pytest
from app.core.security import (
    generate_session_token,
    hash_email,
    hash_password,
    hash_session_token,
    needs_password_rehash,
    normalize_email,
    verify_password,
)
from email_validator import EmailNotValidError


def test_hash_password():
    password = "StrongPassword123!"
    password_hash = hash_password(password)

    assert password_hash != password
    assert password_hash.startswith("$argon2id$")


def test_verify_correct_password():
    password = "StrongPassword123!"
    password_hash = hash_password(password)

    assert verify_password(password, password_hash)


def test_verify_incorrect_password():
    password_hash = hash_password("StrongPassword123!")

    assert not verify_password("WrongPassword", password_hash)


def test_verify_invalid_hash():
    assert not verify_password("password", "invalid-hash")


def test_password_hashes_are_unique():
    password = "StrongPassword123!"

    assert hash_password(password) != hash_password(password)


def test_password_rehash_not_required():
    password_hash = hash_password("StrongPassword123!")

    assert not needs_password_rehash(password_hash)


def test_normalize_email():
    assert normalize_email("  Patient@Example.com  ") == "patient@example.com"


def test_invalid_email():
    with pytest.raises(EmailNotValidError):
        normalize_email("invalid-email")


def test_email_hash_is_deterministic():
    assert hash_email("patient@example.com") == hash_email("patient@example.com")


def test_email_hash_is_case_insensitive():
    assert hash_email("Patient@Example.com") == hash_email("patient@example.com")


def test_email_hash_length():
    assert len(hash_email("patient@example.com")) == 32


def test_different_emails_have_different_hashes():
    assert hash_email("first@example.com") != hash_email("second@example.com")

def test_session_tokens_are_unique():
    assert generate_session_token() != generate_session_token()


def test_session_token_length():
    assert len(generate_session_token()) == 43


def test_session_token_hash_length():
    token = generate_session_token()

    assert len(hash_session_token(token)) == 32


def test_session_token_hash_is_deterministic():
    token = generate_session_token()

    assert hash_session_token(token) == hash_session_token(token)
