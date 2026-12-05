from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_user, login_required, current_user, logout_user
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from . import db
from .models import User, Collection, Project, ProgressUpdate, ProjectLink


auth = Blueprint("auth",__name__)


@auth.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Basic input validation
        if not username or not email or not password:
            flash("Please fill out all fields.", "error")
            return redirect(url_for("auth.register"))

        if len(password) < 8:
            flash("Password must be at least 8 characters.", "error")
            return render_template("register.html")

        # Create the new user
        user = User(username=username, email=email)
        user.set_password(password)

        # Create their default collection
        default_collection = Collection(
            name="General",
            is_default=True,
            user=user
        )

        db.session.add(user)
        db.session.add(default_collection)

        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("That username or email is already in use.", "error")
            return render_template("register.html")

        # Log in the newly registed user
        login_user(user)

        flash("Your account was created successfully!", "success")

        return redirect(url_for("auth.nook"))

    return render_template("register.html")

@auth.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(username=username).first()

        if user is None or not user.check_password(password):
            flash("Invalid username or password.", "error")
            return render_template("login.html")

        login_user(user)

        return redirect(url_for("auth.nook"))

    return render_template("login.html")

@auth.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))

@auth.route("/account/delete", methods=["POST"])
@login_required
def delete_account():
    user = User.query.get(current_user.id)
    password = request.form.get("password", "")

    if not user.check_password(password):
        flash("Incorrect password. Your account was not deleted.", "error")
        return redirect(url_for("auth.nook"))

    logout_user()

    db.session.delete(user)
    db.session.commit()

    flash("Your account has been permanently deleted.", "success")
    return redirect(url_for("auth.login"))

@auth.route("/account/change-password", methods=["POST"])
@login_required
def change_password():
    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")

    # Verify the current password
    if not current_user.check_password(current_password):
        flash("Your current password is incorrect.", "error")
        return redirect(url_for("auth.account_settings"))

    # Validate the new password
    if len(new_password) < 8:
        flash("Your new password must be at least 8 characters.", "error")
        return redirect(url_for("auth.account_settings"))

    if new_password != confirm_password:
        flash("Your new passwords do not match.", "error")
        return redirect(url_for("auth.account_settings"))

    if current_user.check_password(new_password):
        flash("Your new password must be different from your current password.", "error")
        return redirect(url_for("auth.account_settings"))

    # Save the new password
    current_user.set_password(new_password)
    db.session.commit()

    flash("Your password was changed successfully!", "success")
    return redirect(url_for("auth.account_settings"))

@auth.route("/account")
@login_required
def account_settings():
    return render_template("account_settings.html")

@auth.route("/nook")
@login_required
def nook():
    search_query = request.args.get("search", "").strip()
    selected_collection = request.args.get("collection", type=int)
    selected_status = request.args.get("status", "")

    projects_query = Project.query.filter_by(
        user_id=current_user.id
    )

    # Search by project name
    if search_query:
        projects_query = projects_query.filter(
            Project.name.ilike(f"%{search_query}%")
        )

    # Filter by collection
    if selected_collection:
        projects_query = projects_query.filter_by(
            collection_id=selected_collection
        )

    # Filter by status
    valid_statuses = ["idea", "active", "paused", "completed"]

    if selected_status in valid_statuses:
        projects_query = projects_query.filter_by(
            status=selected_status
        )
    else:
        selected_status = ""

    projects = projects_query.order_by(
        func.lower(Project.name).asc(),
        Project.name.asc()
    ).all()

    collections = Collection.query.filter_by(
        user_id=current_user.id
    ).order_by(
        Collection.is_default.desc(),
        func.lower(Collection.name).asc(),
        Collection.name.asc()
    ).all()

    return render_template(
        "nook.html",
        projects=projects,
        collections=collections,
        search_query=search_query,
        selected_collection=selected_collection,
        selected_status=selected_status
    )

@auth.route("/projects/new", methods=["GET", "POST"])
@login_required
def create_project():
    collections = Collection.query.filter_by(
        user_id=current_user.id
    ).all()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        collection_id = request.form.get("collection_id", type=int)
        status = request.form.get("status")

        if not name:
            flash("Project name is required.", "error")
            return redirect(url_for("auth.create_project"))

        collection = Collection.query.filter_by(
            id=collection_id,
            user_id=current_user.id
        ).first()

        if collection is None:
            abort(404)

        valid_statuses = ["idea", "active", "paused", "completed"]

        if status not in valid_statuses:
            flash("Please select a valid project status.", "error")
            return redirect(url_for("auth.create_project"))

        project = Project(
            name=name,
            description=description or None,
            status=status,
            user_id=current_user.id,
            collection_id=collection.id
        )

        db.session.add(project)
        db.session.flush()

        initial_update = ProgressUpdate(
            content="Project created.",
            is_system=True,
            project_id=project.id
        )

        db.session.add(initial_update)
        db.session.commit()

        flash("Project created successfully!", "success")
        return redirect(url_for("auth.nook"))

    return render_template(
        "create_project.html",
        collections=collections
    )

@auth.route("/projects/<int:project_id>")
@login_required
def project_detail(project_id):
    project = Project.query.filter_by(
        id=project_id,
        user_id=current_user.id
    ).first_or_404()

    sorted_links = sorted(
    project.links,
    key=lambda link: (not bool(link.label), (link.label or "").lower())
    )

    return render_template(
        "project_detail.html",
        project=project,
        sorted_links=sorted_links
    )

@auth.route("/projects/<int:project_id>/edit", methods=["GET", "POST"])
@login_required
def edit_project(project_id):
    project = Project.query.filter_by(
        id=project_id,
        user_id=current_user.id
    ).first_or_404()

    collections = Collection.query.filter_by(
        user_id=current_user.id
    ).all()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "")
        collection_id = request.form.get("collection_id", type=int)
        status = request.form.get("status")

        if not name:
            flash("Project name is required.", "error")
            return redirect(url_for(
                "auth.edit_project",
                project_id=project.id
            ))

        collection= Collection.query.filter_by(
            id=collection_id,
            user_id=current_user.id
        ).first()

        if collection is None:
            abort(404)

        valid_statuses = ["idea", "active", "paused","completed"]

        if status not in valid_statuses:
            flash("Please select a valid project status.", "error")
            return redirect(url_for(
                "auth.edit_project",
                project_id=project.id
            ))

        # Save the original values before making changes.
        old_status = project.status
        old_collection_id = project.collection_id
        old_collection_name = project.collection.name

        # Apply the project changes.
        project.name = name
        project.description = description or None
        project.collection_id = collection.id
        project.status = status

        # Record a status change.
        if old_status != status:
            status_update = ProgressUpdate(
                content=f"Status changed from {old_status.title()} to {status.title()}.",
                is_system=True,
                project_id=project.id
            )
            db.session.add(status_update)

        # Record a collection change.
        if old_collection_id != collection.id:
            collection_update = ProgressUpdate(
                content=f"Moved from {old_collection_name} to {collection.name}.",
                is_system=True,
                project_id=project.id
            )
            db.session.add(collection_update)

        db.session.commit()

        flash("Project updated successfully!", "success")

        return redirect(url_for(
            "auth.project_detail",
            project_id=project.id
        ))

    return render_template(
        "edit_project.html",
        project=project,
        collections=collections
    )

@auth.route("/projects/<int:project_id>/delete", methods=["POST"])
@login_required
def delete_project(project_id):
    project = Project.query.filter_by(
        id=project_id, user_id=current_user.id
    ).first_or_404()

    db.session.delete(project)
    db.session.commit()

    flash("Project deleted successfully!", "success")
    return redirect(url_for("auth.nook"))


@auth.route("/projects/<int:project_id>/updates", methods=["POST"])
@login_required
def add_progress_update(project_id):
    project = Project.query.filter_by(
        id=project_id,
        user_id=current_user.id
    ).first_or_404()

    content = request.form.get("content", "").strip()

    if not content:
        flash("Progress update cannot be empty.", "error")
        return redirect(
            url_for("auth.project_detail", project_id=project.id)
        )

    update = ProgressUpdate(
        content=content,
        is_system=False,
        project_id=project.id
    )

    db.session.add(update)
    db.session.commit()

    flash("Progress update added!", "success")
    return redirect(
        url_for("auth.project_detail", project_id=project.id)
    )

@auth.route("/projects/<int:project_id>/updates/<int:update_id>/delete", methods=["POST"])
@login_required
def delete_progress_update(project_id, update_id):
    project = Project.query.filter_by(
        id=project_id,
        user_id=current_user.id
    ).first_or_404()

    update = ProgressUpdate.query.filter_by(
        id=update_id,
        project_id=project.id,
        is_system=False
    ).first_or_404()

    db.session.delete(update)
    db.session.commit()

    flash("Progress update deleted.", "success")
    return redirect(
        url_for("auth.project_detail", project_id=project.id)
    )

@auth.route(
    "/projects/<int:project_id>/updates/<int:update_id>/edit",
    methods=["GET", "POST"]
)
@login_required
def edit_progress_update(project_id, update_id):
    project = Project.query.filter_by(
        id=project_id,
        user_id=current_user.id
    ).first_or_404()

    update = ProgressUpdate.query.filter_by(
        id=update_id,
        project_id=project.id,
        is_system=False
    ).first_or_404()

    if request.method == "POST":
        content = request.form.get("content", "").strip()

        if not content:
            flash("Progress update cannot be empty.", "error")
            return redirect(
                url_for(
                    "auth.project_detail",
                    project_id=project.id
                )
            )

        update.content = content
        db.session.commit()

        flash("Progress update edited successfully!", "success")
        return redirect(
            url_for("auth.project_detail", project_id=project.id)
        )

    return render_template(
        "edit_progress_update.html",
        project=project,
        update=update
    )

@auth.route("/projects/<int:project_id>/links", methods=["POST"])
@login_required
def add_project_link(project_id):
    project = Project.query.filter_by(
        id=project_id,
        user_id=current_user.id
    ).first_or_404()

    label = request.form.get("label", "").strip()
    url = request.form.get("url", "").strip()

    if not url:
        flash("A URL is required.", "error")
        return redirect(
            url_for("auth.project_detail", project_id=project.id)
        )

    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    link = ProjectLink(
        label=label or None,
        url=url,
        project_id=project.id
    )

    db.session.add(link)
    db.session.commit()

    flash("Project link added successfully!", "success")
    return redirect(
        url_for("auth.project_detail", project_id=project.id)
    )

@auth.route(
    "/projects/<int:project_id>/links/<int:link_id>/edit",
    methods=["POST"]
)
@login_required
def edit_project_link(project_id, link_id):
    project = Project.query.filter_by(
        id=project_id,
        user_id=current_user.id
    ).first_or_404()

    link = ProjectLink.query.filter_by(
        id=link_id,
        project_id=project.id
    ).first_or_404()

    label = request.form.get("label", "").strip()
    url = request.form.get("url", "").strip()

    if not url:
        flash("A URL is required.", "error")
        return redirect(
            url_for("auth.project_detail", project_id=project.id)
        )

    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    link.label = label or None
    link.url = url

    db.session.commit()

    flash("Project link updated successfully!", "success")
    return redirect(
        url_for("auth.project_detail", project_id=project.id)
    )

@auth.route(
    "/projects/<int:project_id>/links/<int:link_id>/delete",
    methods=["POST"]
)
@login_required
def delete_project_link(project_id, link_id):
    project = Project.query.filter_by(
        id=project_id,
        user_id=current_user.id
    ).first_or_404()

    link = ProjectLink.query.filter_by(
        id=link_id,
        project_id=project.id
    ).first_or_404()

    db.session.delete(link)
    db.session.commit()

    flash("Project link deleted.", "success")
    return redirect(
        url_for("auth.project_detail", project_id=project.id)
    )

@auth.route("/collections/new", methods=["GET", "POST"])
@login_required
def create_collection():
    if request.method == "POST":
        name = request.form.get("name", "").strip()

        if not name:
            flash("Collection name is required", "error")
            return redirect(url_for("auth.create_collection"))

        if len(name) > 100:
            flash("Collection names cannot exceed 100 characters.", "error")
            return redirect(url_for("auth.create_collection"))

        existing = Collection.query.filter_by(
            user_id=current_user.id, name=name
        ).first()

        if existing:
            flash("You already have a collection with that name.", "error")
            return redirect(url_for("auth.create_collection"))

        collection = Collection(
            name=name,
            user_id=current_user.id
        )

        db.session.add(collection)
        db.session.commit()

        flash("Collection created successfully!", "success")
        return redirect(url_for("auth.nook"))

    return render_template("create_collection.html")

@auth.route("/collections/<int:collection_id>/edit", methods=["GET", "POST"])
@login_required
def edit_collection(collection_id):
    collection = Collection.query.filter_by(
        id=collection_id,
        user_id=current_user.id
    ).first_or_404()

    if collection.is_default:
        flash("The default collection cannot be renamed.", "error")
        return redirect(url_for("auth.nook"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()

        if not name:
            flash("Collection name is required", "error")
            return redirect(url_for(
                "auth.edit_collection", collection_id=collection.id
            ))

        existing = Collection.query.filter(
            Collection.user_id == current_user.id,
            Collection.name == name,
            Collection.id != collection.id
        ).first()

        if existing:
            flash("You already have a collection with that name.", "error")
            return redirect(url_for(
                "auth.edit_collection", collection_id=collection.id
            ))

        collection.name = name
        db.session.commit()

        flash("Collection renamed successfully!", "success")
        return redirect(url_for("auth.nook"))

    return render_template("edit_collection.html", collection=collection)

@auth.route("/collections/<int:collection_id>/delete", methods=["POST"])
@login_required
def delete_collection(collection_id):
    collection = Collection.query.filter_by(
        id=collection_id,
        user_id=current_user.id
    ).first_or_404()

    if collection.is_default:
        flash("The default collection cannot be deleted.", "error")
        return redirect(url_for("auth.nook"))

    if collection.projects:
        flash(
            "This collection conatins projects. Move or delete them before deleting the collection.",
            "error"
        )
        return redirect(url_for("auth.nook"))

    db.session.delete(collection)
    db.session.commit()

    flash("Collection deleted successfully!", "success")
    return redirect(url_for("auth.nook"))