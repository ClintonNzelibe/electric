from flask import abort, Blueprint, current_app, flash, redirect, render_template, request, send_from_directory, url_for

from elec import db, limiter
from elec.model import Message, Project, QuoteRequest, Service
from elec.utils import form_fields, save_changes


user = Blueprint("user", __name__)


@user.get("/")
def home():
    projects = Project.query.order_by(Project.created_at.desc(), Project.id.desc()).limit(3).all()
    return render_template("home.html", latest_projects=projects)


@user.get("/services/")
def services():
    return render_template("services.html", services=Service.query.order_by(Service.id).all())


@user.get("/projects")
def projects():
    projects = Project.query.order_by(Project.created_at.desc(), Project.id.desc()).all()
    return render_template("projects.html", projects=projects)


@user.get("/about")
def about():
    return render_template("about.html")


@user.get("/media/<filename>")
def public_media(filename):
    return send_from_directory(current_app.config["UPLOAD_ROOT"] / "public", filename, mimetype="image/webp")


@user.route("/contact", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def contact():
    if request.method == "POST":
        values = form_fields({"name": 200, "email": 200, "message": 5000})
        values.update(form_fields({"phone": 50}, required=False))
        with save_changes():
            db.session.add(Message(**values))
        flash("Your message has been sent successfully.", "success")
        return redirect(url_for("user.contact"))
    return render_template("contact.html")


@user.route("/quote", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def quote():
    if request.method == "POST":
        values = form_fields({
            "name": 120, "email": 120, "phone": 50, "service_type": 100,
            "location": 150, "description": 5000,
        })
        with save_changes() as upload:
            filename = upload("image", "quotes")
            db.session.add(QuoteRequest(**values, image_filename=filename))
        flash("Quote request submitted successfully.", "success")
        return redirect(url_for("user.quote"))
    return render_template("quote.html")


@user.get("/index/")
def index():
    if not current_app.config["LOCAL"]:
        abort(404)
    return render_template("index.html")
