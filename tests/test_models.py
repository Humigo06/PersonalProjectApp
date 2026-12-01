from app import db
from app.models import Collection, ProgressUpdate, Project, ProjectLink, User


def test_password_hashing(app):
    with app.app_context():
        user = User(username="hashtest", email="hash@example.com")
        user.set_password("secret123")

        assert user.password_hash != "secret123"
        assert user.check_password("secret123")
        assert not user.check_password("wrong")


def test_model_relationships(app, user, collection, project):
    with app.app_context():
        user_model = db.session.get(User, user)
        collection_model = db.session.get(Collection, collection)
        project_model = db.session.get(Project, project)

        link = ProjectLink(
            label="Repository",
            url="https://example.com/repo",
            project=project_model,
        )
        update = ProgressUpdate(
            content="Started implementation",
            project=project_model,
        )
        db.session.add_all([link, update])
        db.session.commit()

        assert project_model in collection_model.projects
        assert project_model in user_model.projects
        assert project_model.links[0].url == "https://example.com/repo"
        assert project_model.updates[0].content == "Started implementation"
        assert update.created_at is not None
