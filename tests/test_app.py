from app import db
from app.models import Collection, ProgressUpdate, Project, ProjectLink, User


def test_home_page_is_available(client):
    response = client.get("/")

    assert response.status_code == 200
    assert b"Project Tracker is running!" in response.data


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
    assert response.headers["Location"].endswith("/library")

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
    response = logged_in_client.get("/library")
    assert response.status_code == 200

    response = logged_in_client.get("/logout")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")

    assert client.get("/library").status_code == 302


def test_login_rejects_invalid_password(client, user):
    response = client.post(
        "/login",
        data={"username": "alice", "password": "wrong"},
    )

    assert response.status_code == 200
    assert b"Invalid username or password." in response.data


def test_library_requires_login(client):
    response = client.get("/library")

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
