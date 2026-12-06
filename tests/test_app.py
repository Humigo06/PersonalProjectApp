import pytest

from app import db
from app.models import Collection, User


def test_home_redirects_to_login(client):
    response = client.get("/")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_registration_creates_user_and_default_collection(client, app):
    response = client.post(
        "/register",
        data={
            "username": "newuser",
            "email": "NEWUSER@example.com",
            "password": "password123",
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/nook")

    with app.app_context():
        user = User.query.filter_by(username="newuser").one()
        assert user.email == "newuser@example.com"
        assert user.check_password("password123")
        assert Collection.query.filter_by(
            user_id=user.id,
            name="General",
            is_default=True,
        ).one()


def test_registration_requires_all_fields(client):
    response = client.post(
        "/register",
        data={"username": "", "email": "", "password": ""},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/register")


def test_registration_rejects_short_password(client):
    response = client.post(
        "/register",
        data={
            "username": "short",
            "email": "short@example.com",
            "password": "short",
        },
    )

    assert response.status_code == 200
    assert b"Password must be at least 8 characters." in response.data


def test_login_and_logout(logged_in_client, client):
    assert logged_in_client.get("/nook").status_code == 200

    response = logged_in_client.get("/logout")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")

    assert client.get("/nook").status_code == 302


def test_login_rejects_invalid_password(client, user):
    response = client.post(
        "/login",
        data={"username": "alice", "password": "wrong"},
    )

    assert response.status_code == 200
    assert b"Invalid username or password." in response.data


def test_nook_requires_login(client):
    response = client.get("/nook")

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_change_password(logged_in_client, app, user):
    response = logged_in_client.post(
        "/account/change-password",
        data={
            "current_password": "password123",
            "new_password": "new-password-123",
            "confirm_password": "new-password-123",
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/account")

    with app.app_context():
        account = db.session.get(User, user)
        assert account.check_password("new-password-123")
        assert not account.check_password("password123")


@pytest.mark.parametrize(
    ("current_password", "new_password", "confirm_password", "message"),
    [
        (
            "wrong-password",
            "new-password-123",
            "new-password-123",
            "Your current password is incorrect.",
        ),
        (
            "password123",
            "short",
            "short",
            "Your new password must be at least 8 characters.",
        ),
        (
            "password123",
            "new-password-123",
            "different-password",
            "Your new passwords do not match.",
        ),
        (
            "password123",
            "password123",
            "password123",
            "Your new password must be different from your current password.",
        ),
    ],
)
def test_change_password_rejects_invalid_input(
    logged_in_client,
    app,
    user,
    current_password,
    new_password,
    confirm_password,
    message,
):
    response = logged_in_client.post(
        "/account/change-password",
        data={
            "current_password": current_password,
            "new_password": new_password,
            "confirm_password": confirm_password,
        },
        follow_redirects=True,
    )

    assert message.encode() in response.data

    with app.app_context():
        account = db.session.get(User, user)
        assert account.check_password("password123")


def test_change_password_requires_login(client):
    response = client.post(
        "/account/change-password",
        data={
            "current_password": "password123",
            "new_password": "new-password-123",
            "confirm_password": "new-password-123",
        },
    )

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
