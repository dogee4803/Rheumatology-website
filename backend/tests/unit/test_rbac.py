from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.api.dependencies import require_roles
from app.models.enums import UserRole
from app.models.user import User


def make_user(role: UserRole) -> User:
    return User(
        id=uuid4(),
        role=role,
        is_active=True,
    )


@pytest.mark.parametrize(
    "allowed_role",
    list(UserRole),
)
@pytest.mark.parametrize(
    "actual_role",
    list(UserRole),
)
def test_role_access(
    allowed_role: UserRole,
    actual_role: UserRole,
):
    user = make_user(actual_role)
    check_role = require_roles(allowed_role)

    if actual_role == allowed_role:
        assert check_role(user) is user
    else:
        with pytest.raises(HTTPException) as exc:
            check_role(user)

        assert exc.value.status_code == 403


@pytest.mark.parametrize(
    "role",
    [UserRole.curator, UserRole.admin],
)
def test_multiple_allowed_roles(role: UserRole):
    user = make_user(role)

    check_role = require_roles(
        UserRole.curator,
        UserRole.admin,
    )

    assert check_role(user) is user


def test_multiple_roles_reject_patient():
    user = make_user(UserRole.patient)

    check_role = require_roles(
        UserRole.curator,
        UserRole.admin,
    )

    with pytest.raises(HTTPException) as exc:
        check_role(user)

    assert exc.value.status_code == 403


def test_empty_allowed_roles():
    with pytest.raises(ValueError):
        require_roles()
