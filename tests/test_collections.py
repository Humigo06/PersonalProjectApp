from app import db
from app.models import Collection, Project


def test_create_collection(logged_in_client, app, user):
    response = logged_in_client.post(
        "/collections/new",
        data={"name": "  Work  "},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/library")

    with app.app_context():
        assert Collection.query.filter_by(
            name="Work",
            user_id=user,
        ).one()


def test_create_collection_rejects_duplicate(
    logged_in_client, collection
):
    response = logged_in_client.post(
        "/collections/new",
        data={"name": "General"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/collections/new")


def test_create_collection_rejects_name_over_100_characters(
    logged_in_client
):
    response = logged_in_client.post(
        "/collections/new",
        data={"name": "x" * 101},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/collections/new")


def test_edit_collection(logged_in_client, app, user):
    with app.app_context():
        normal = Collection(name="Normal", user_id=user)
        db.session.add(normal)
        db.session.commit()
        normal_id = normal.id

    response = logged_in_client.post(
        f"/collections/{normal_id}/edit",
        data={"name": "Renamed"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/library")

    with app.app_context():
        assert db.session.get(Collection, normal_id).name == "Renamed"


def test_default_collection_cannot_be_deleted(
    logged_in_client, app, collection
):
    response = logged_in_client.post(
        f"/collections/{collection}/delete"
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/library")

    with app.app_context():
        assert db.session.get(Collection, collection) is not None


def test_collection_with_project_cannot_be_deleted(
    logged_in_client, app, user
):
    with app.app_context():
        other = Collection(name="Other", user_id=user)
        db.session.add(other)
        db.session.flush()
        project = Project(
            name="Blocked",
            status="idea",
            user_id=user,
            collection_id=other.id,
        )
        db.session.add(project)

        general = Collection(name="General", is_default=True, user_id=user)
        db.session.add(general)
        db.session.commit()
        general_id = general.id

    response = logged_in_client.post(
        f"/collections/{general_id}/delete"
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/library")
