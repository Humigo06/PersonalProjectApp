from app import db
from app.models import Collection, Project


def test_create_project(logged_in_client, app, user, collection):
    response = logged_in_client.post(
        "/projects/new",
        data={
            "name": "  New Project  ",
            "description": "  Details  ",
            "collection_id": str(collection),
            "status": "active",
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/library")

    with app.app_context():
        project = Project.query.filter_by(name="New Project").one()
        assert project.description == "Details"
        assert project.status == "active"
        assert project.user_id == user
        assert project.collection_id == collection


def test_create_project_rejects_missing_name(logged_in_client):
    response = logged_in_client.post(
        "/projects/new",
        data={"name": "", "collection_id": "1", "status": "idea"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/projects/new")


def test_create_project_rejects_foreign_collection(
    logged_in_client, app, user
):
    with app.app_context():
        from app.models import User
        other = User(username="bob", email="bob@example.com")
        other.set_password("password123")
        db.session.add(other)
        db.session.flush()
        foreign = Collection(name="Foreign", user_id=other.id)
        db.session.add(foreign)
        db.session.commit()
        foreign_id = foreign.id

    response = logged_in_client.post(
        "/projects/new",
        data={
            "name": "Unauthorized",
            "collection_id": str(foreign_id),
            "status": "idea",
        },
    )

    assert response.status_code == 404


def test_project_detail_and_ownership(logged_in_client, app, project):
    response = logged_in_client.get(f"/projects/{project}")
    assert response.status_code == 200
    assert b"Test Project" in response.data

    response = logged_in_client.get("/projects/999")
    assert response.status_code == 404


def test_edit_project(logged_in_client, app, project, collection):
    response = logged_in_client.post(
        f"/projects/{project}/edit",
        data={
            "name": "Renamed",
            "description": "Updated",
            "collection_id": str(collection),
            "status": "completed",
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith(f"/projects/{project}")

    with app.app_context():
        updated = db.session.get(Project, project)
        assert updated.name == "Renamed"
        assert updated.description == "Updated"
        assert updated.status == "completed"


def test_delete_project(logged_in_client, app, project):
    response = logged_in_client.post(f"/projects/{project}/delete")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/library")

    with app.app_context():
        assert db.session.get(Project, project) is None
