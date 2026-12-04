import os
from ipaddress import ip_address
from datetime import date

from dotenv import load_dotenv
from flask import Flask, current_app, flash, render_template, request, url_for
from flask_bcrypt import Bcrypt
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_login import LoginManager, current_user
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.middleware.proxy_fix import ProxyFix


db = SQLAlchemy()
bcrypt = Bcrypt()
migrate = Migrate()
csrf = CSRFProtect()
login_manager = LoginManager()
def rate_limit_address():
    if current_app.config["RAILWAY_EDGE_HEADERS"]:
        try:
            return str(ip_address(request.headers.get("X-Real-IP", "")))
        except ValueError:
            pass
    return get_remote_address()


limiter = Limiter(rate_limit_address)


def create_app():
    load_dotenv()
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_pyfile("config.py")
    proxy_hops = int(os.environ.get("TRUSTED_PROXY_HOPS", "0"))
    app.config['RAILWAY_EDGE_HEADERS'] = app.config['RAILWAY_PRIVATE'] and proxy_hops == 1
    if proxy_hops:
        app.wsgi_app = ProxyFix(
            app.wsgi_app, x_for=0 if app.config["RAILWAY_PRIVATE"] else proxy_hops,
            x_proto=proxy_hops,
        )

    db.init_app(app)
    bcrypt.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    login_manager.login_view = "admin.login"
    login_manager.init_app(app)
    limiter.init_app(app)

    from elec.admin_routes import admin_bp
    from elec.create_admin import create_admin, init_settings
    from elec.model import Settings
    from elec.user_routes import user

    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(user)
    app.cli.add_command(create_admin)
    app.cli.add_command(init_settings)

    @app.context_processor
    def inject_settings():
        settings = db.session.get(Settings, 1) or Settings(
            company_name="Ekenedilichukwu Global Concept"
        )
        return dict(settings=settings, current_year=date.today().year)

    @app.get("/health")
    def health():
        return "OK"

    @app.get("/ready")
    def ready():
        try:
            settings = db.session.get(Settings, 1)
        except SQLAlchemyError:
            return "Unavailable", 503
        return ("OK", 200) if settings and limiter.storage.check() else ("Unavailable", 503)

    @app.errorhandler(400)
    @app.errorhandler(413)
    @app.errorhandler(429)
    def form_error(error):
        if not request.blueprint or request.method != "POST":
            return error
        messages = {
            413: "The upload is too large. Keep the request under 12 MB.",
            429: "Too many attempts. Try again in a minute.",
        }
        message = messages.get(error.code, error.description)
        admin_request = request.blueprint == "admin"
        workspace = admin_request and current_user.is_authenticated
        retry_endpoint = {
            "admin.update_settings": "admin.admin_settings",
            "admin.delete_service": "admin.admin_services",
            "admin.delete_project": "admin.admin_projects",
            "admin.delete_quote": "admin.admin_quotes",
            "admin.admin_delete_message": "admin.admin_messages",
            "admin.logout": "admin.dashboard",
        }.get(request.endpoint, request.endpoint)
        if admin_request and not workspace:
            retry_endpoint = "admin.login"
        same_route = retry_endpoint == request.endpoint
        retry = url_for(retry_endpoint, **(request.view_args or {})) if same_route else url_for(retry_endpoint)
        flash(message, "danger")
        template = "admin/form_error.html" if workspace else "partials/form_error.html"
        if error.code == 400 and request.endpoint in {"user.contact", "user.quote"}:
            template = request.endpoint.split(".")[-1] + ".html"
        response = error.get_response()
        response.set_data(render_template(template, message=message, retry=retry, retry_label="Try again"))
        response.mimetype = "text/html"
        return response

    @app.after_request
    def response_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; object-src 'none'; base-uri 'self'; "
            "frame-ancestors 'none'; form-action 'self'; "
            "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "font-src 'self' https://cdn.jsdelivr.net; "
            "img-src 'self' data: https://upload.wikimedia.org; "
            "frame-src https://www.google.com;",
        )
        if request.path.startswith("/admin"):
            response.headers["Cache-Control"] = "no-store"
        return response

    return app


@login_manager.user_loader
def load_user(user_id):
    from elec.model import User
    return db.session.get(User, int(user_id)) if user_id.isdecimal() else None
