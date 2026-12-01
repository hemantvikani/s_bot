import pytest
from pydantic import ValidationError

from app.models.schemas import LoginRequest, RegisterRequest


def test_login_accepts_existing_short_branch_password() -> None:
    request = LoginRequest(username="12345", password="12345@@")

    assert request.password == "12345@@"


def test_new_user_password_still_requires_letters_and_numbers() -> None:
    with pytest.raises(ValidationError):
        RegisterRequest(
            email="admin@example.com",
            full_name="Sample Admin",
            date_of_birth="1990-01-01",
            username="adminuser",
            password="12345678",
        )


def test_register_request_accepts_is_admin_flag() -> None:
    request = RegisterRequest(
        email="admin@example.com",
        full_name="Sample Admin",
        date_of_birth="1990-01-01",
        username="adminuser",
        password="Pass1234",
        is_admin=True,
    )

    assert request.is_admin is True
