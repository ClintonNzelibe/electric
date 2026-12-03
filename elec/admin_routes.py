from urllib.parse import urlsplit

from flask import abort, Blueprint, current_app, flash, redirect, render_template, request, send_from_directory, session, url_for
from flask_login import login_required, login_user, logout_user
from sqlalchemy import or_
from werkzeug.exceptions import BadRequest

from elec import db, limiter
from elec.model import Message, Project, QuoteRequest, Service, Settings, User
from elec.utils import form_fields, save_changes


admin_bp = Blueprint("admin", __name__)
SERVICE_FIELDS = {"title": 200, "category": 120, "description": 5000}
PROJECT_FIELDS = {"title": 200, "category": 100}
SETTINGS_FIELDS = {
    "company_name": 200, "slogan": 300, "about_text": 5000,
    "phone": 50, "phone_alt": 50, "email": 120, "address": 300,
    "whatsapp_number": 50, "facebook": 300, "instagram": 300, "twitter": 300, "youtube": 300,
}


@admin_bp.route("/login", methods=["GET", "POST"], strict_slashes=False)
@limiter.limit("5 per minute", methods=["POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first() if 1 <= len(username) <= 150 else None
        if user and 1 <= len(password.encode("utf-8")) <= 72 and user.check_password(password):
            session.clear()
            session.permanent = True
            login_user(user)
            flash("Logged in successfully.", "success")
            return redirect(url_for("admin.dashboard"))
        flash("Invalid username or password.", "danger")
        return redirect(url_for("admin.login"))
    return render_template("admin/admin_login.html")


@admin_bp.post("/logout")
@login_required
def logout():
    logout_user()
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("admin.login"))


@admin_bp.get("/dashboard")
@login_required
def dashboard():
    return render_template(
        "admin/admin_dashboard.html",
        total_services=Service.query.count(), total_projects=Project.query.count(),
        total_quotes=QuoteRequest.query.count(), total_messages=Message.query.count(),
        recent_quotes=QuoteRequest.query.order_by(QuoteRequest.date_created.desc()).limit(6).all(),
        recent_messages=Message.query.order_by(Message.created_at.desc()).limit(6).all(),
    )



def render_records(template, records, model, date_field, search_fields, category_field=None):
    query = request.args.get("q", "").strip()[:100]
    category = request.args.get("category", "").strip()[:120] if category_field is not None else ""
    rows = model.query
    categories = []
    if category_field is not None:
        categories = db.session.scalars(
            db.select(category_field).where(category_field.is_not(None), category_field != "")
            .distinct().order_by(category_field)
        ).all()
        if category:
            rows = rows.filter(category_field == category)
    if query:
        rows = rows.filter(or_(*(field.icontains(query, autoescape=True) for field in search_fields)))
    requested_page = min(max(request.args.get('page', 1, type=int), 1), 100000)
    page = rows.order_by(date_field.desc(), model.id.desc()).paginate(
        page=requested_page, per_page=15, error_out=False
    )
    return render_template(
        template, page=page, query=query, category=category, categories=categories,
        **{records: page.items},
    )

@admin_bp.get("/services")
@login_required
def admin_services():
    return render_records("admin/services.html", "services", Service, Service.created_at,
                          (Service.title, Service.category, Service.description), Service.category)


@admin_bp.route("/services/edit/<int:service_id>", methods=["GET", "POST"])
@login_required
def edit_service(service_id=None):
    service = db.get_or_404(Service, service_id) if service_id is not None else Service()
    if request.method == "POST":
        values = form_fields(SERVICE_FIELDS)
        with save_changes() as upload:
            for field, value in values.items():
                setattr(service, field, value)
            filename = upload("image")
            if filename:
                service.image = service.image_path = filename
            db.session.add(service)
        flash("Service saved successfully.", "success")
        return redirect(url_for("admin.admin_services"))
    template = "edit_service.html" if service_id is not None else "add_service.html"
    return render_template(f"admin/{template}", service=service)


admin_bp.add_url_rule("/services/add", endpoint="add_service", view_func=edit_service, methods=["GET", "POST"])


@admin_bp.post("/services/delete/<int:service_id>")
@login_required
def delete_service(service_id):
    return delete_record(Service, service_id, "admin.admin_services")


@admin_bp.get("/projects")
@login_required
def admin_projects():
    return render_records("admin/projects.html", "projects", Project, Project.created_at,
                          (Project.title, Project.category, Project.location), Project.category)


@admin_bp.route("/admin/projects/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_project(id=None):
    project = db.get_or_404(Project, id) if id is not None else Project()
    if request.method == "POST":
        values = form_fields(PROJECT_FIELDS)
        values.update(form_fields({"location": 200, "description": 5000}, required=False))
        with save_changes() as upload:
            for field, value in values.items():
                setattr(project, field, value)
            for field in ("before_image", "after_image"):
                filename = upload(field)
                if filename:
                    setattr(project, field, filename)
            db.session.add(project)
        flash("Project saved successfully.", "success")
        return redirect(url_for("admin.admin_projects"))
    template = "edit_project.html" if id is not None else "add_project.html"
    return render_template(f"admin/{template}", project=project)


admin_bp.add_url_rule("/admin/projects/add", endpoint="add_project", view_func=edit_project, methods=["GET", "POST"])


@admin_bp.post("/projects/delete/<int:id>")
@login_required
def delete_project(id):
    return delete_record(Project, id, "admin.admin_projects")


@admin_bp.get("/admin/quotes")
@login_required
def admin_quotes():
    return render_records("admin/quotes.html", "quotes", QuoteRequest, QuoteRequest.date_created,
                          (QuoteRequest.name, QuoteRequest.email, QuoteRequest.phone,
                           QuoteRequest.service_type, QuoteRequest.location), QuoteRequest.service_type)


@admin_bp.post("/admin/quotes/delete/<int:id>")
@login_required
def delete_quote(id):
    return delete_record(QuoteRequest, id, "admin.admin_quotes")


@admin_bp.get("/admin/quotes/<int:id>")
@login_required
def admin_view_quote(id):
    return render_template("admin/view_quote.html", quote=db.get_or_404(QuoteRequest, id))


@admin_bp.get("/quotes/<int:id>/attachment")
@login_required
def quote_attachment(id):
    quote = db.get_or_404(QuoteRequest, id)
    if not quote.image_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_ROOT"] / "quotes", quote.image_filename, mimetype="image/webp")


@admin_bp.get("/admin/messages")
@login_required
def admin_messages():
    return render_records("admin/messages.html", "messages", Message, Message.created_at,
                          (Message.name, Message.email, Message.phone, Message.message))


@admin_bp.get("/admin/messages/<int:id>")
@login_required
def admin_view_message(id):
    return render_template("admin/view_message.html", message=db.get_or_404(Message, id))


@admin_bp.post("/admin/messages/delete/<int:id>")
@login_required
def admin_delete_message(id):
    return delete_record(Message, id, "admin.admin_messages")


def delete_record(model, record_id, destination):
    with save_changes():
        db.session.delete(db.get_or_404(model, record_id))
    flash("Record deleted.", "success")
    return redirect(url_for(destination))


@admin_bp.get("/settings")
@login_required
def admin_settings():
    return render_template("admin/settings.html", settings=db.get_or_404(Settings, 1))


@admin_bp.post("/settings/update")
@login_required
def update_settings():
    settings = db.get_or_404(Settings, 1)
    values = form_fields(SETTINGS_FIELDS, required=False)
    if not values["company_name"]:
        raise BadRequest("Enter a company name.")
    for field in ("facebook", "instagram", "twitter", "youtube"):
        value = values[field]
        if value:
            try:
                url = urlsplit(value)
                valid = url.scheme in {"http", "https"} and url.hostname
            except ValueError:
                valid = False
            if not valid:
                raise BadRequest("Enter an HTTP or HTTPS social link.")
    with save_changes() as upload:
        for field, value in values.items():
            setattr(settings, field, value)
        for field, column in (("logo", "logo_filename"), ("hero_image", "hero_image_filename")):
            filename = upload(field)
            if filename:
                setattr(settings, column, filename)
    flash("Settings updated successfully.", "success")
    return redirect(url_for("admin.admin_settings"))
