from app import db
from app.models import Collection, Project, User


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


def test_create_project_rejects_missing_name(logged_in_client, collection):
    response = logged_in_client.post(
        "/projects/new",
        data={"name": "", "collection_id": str(collection), "status": "idea"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/projects/new")


def test_create_project_rejects_foreign_collection(
    logged_in_client, app
):
    with app.app_context():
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


def test_project_detail_and_missing_project(logged_in_client, project):
    response = logged_in_client.get(f"/projects/{project}")
    assert response.status_code == 200
    assert b"Test Project" in response.data

    assert logged_in_client.get("/projects/999").status_code == 404


def test_library_sorts_projects_and_keeps_general_first(
    logged_in_client, app, user, collection
):
    with app.app_context():
        alpha_collection = Collection(name="alpha", user_id=user)
        zulu_collection = Collection(name="Zulu", user_id=user)
        db.session.add_all([alpha_collection, zulu_collection])
        db.session.flush()
        db.session.add_all([
            Project(
                name="zebra",
                user_id=user,
                collection_id=collection,
            ),
            Project(
                name="Apple",
                user_id=user,
                collection_id=collection,
            ),
        ])
        db.session.commit()

    response = logged_in_client.get("/library")
    assert response.status_code == 200
    html = response.get_data(as_text=True)

    assert html.index("<h3>General</h3>") < html.index("<h3>alpha</h3>")
    assert html.index("<h3>alpha</h3>") < html.index("<h3>Zulu</h3>")
    assert html.index("Apple") < html.index("zebra")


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
