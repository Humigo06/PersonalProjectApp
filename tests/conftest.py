import pytest

from app import create_app, db
from app.models import Collection, Project, User


@pytest.fixture()
def app():
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret",
        "SQLALCHEMY_DATABASE_URI": "sqlite://",
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
    })

    with app.app_context():
        db.create_all()

    yield app

    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def runner(app):
    return app.test_cli_runner()


@pytest.fixture()
def user(app):
    with app.app_context():
        user = User(username="alice", email="alice@example.com")
        user.set_password("password123")
        db.session.add(user)
        db.session.commit()
        return user.id


@pytest.fixture()
def logged_in_client(client, app, user):
    with app.app_context():
        client.post(
            "/login",
            data={"username": "alice", "password": "password123"},
        )
    return client


@pytest.fixture()
def collection(app, user):
    with app.app_context():
        collection = Collection(
            name="General",
            is_default=True,
            user_id=user,
        )
        db.session.add(collection)
        db.session.commit()
        return collection.id


@pytest.fixture()
def project(app, user, collection):
    with app.app_context():
        project = Project(
            name="Test Project",
            description="A project description",
            status="active",
            user_id=user,
            collection_id=collection,
        )
        db.session.add(project)
        db.session.commit()
        return project.id
