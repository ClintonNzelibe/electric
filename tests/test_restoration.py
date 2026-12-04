"""Integration checks for a new, explicitly selected local MySQL QA schema."""
import io
import os
import re
import secrets
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from sqlalchemy import inspect
from sqlalchemy.engine import make_url

from elec import create_app, db
from elec.model import Message, Project, QuoteRequest, Service, Settings, User


class RestorationTest(unittest.TestCase):
    def test_fresh_mysql_workflows(self):
        qa_url = os.environ.get("POWERHOUSE_QA_MYSQL_URL")
        if not qa_url:
            self.skipTest("Set POWERHOUSE_QA_MYSQL_URL to an empty local QA schema.")
        url = make_url(qa_url)
        self.assertIn(url.host, {"127.0.0.1", "localhost", "db"})
        self.assertRegex(url.database, r"^powerhouse_qa_[a-z0-9]+$")
        with tempfile.TemporaryDirectory() as uploads:
            self.run_workflows(url, Path(uploads))

    def run_workflows(self, url, uploads):
        from unittest.mock import patch

        with patch.dict(os.environ, {
            "APP_ENV": "local", "SECRET_KEY": secrets.token_hex(48),
            "MYSQL_URL": url.render_as_string(hide_password=False),
            "TRUSTED_HOSTS": "localhost,127.0.0.1", "UPLOAD_ROOT": str(uploads),
            "RATELIMIT_STORAGE_URI": "memory://", "TRUSTED_PROXY_HOPS": "0",
        }):
            app = create_app()
        app.testing = True
        runner = app.test_cli_runner()
        client = app.test_client()
        guest = app.test_client()

        def post(path, form, source=None, browser=client):
            page = browser.get(source or path)
            token = re.search(rb'name="csrf_token" value="([^"]+)"', page.data)
            self.assertIsNotNone(token, f"Missing CSRF token on {source or path}")
            return browser.post(path, data={**form, "csrf_token": token[1].decode()})

        def image():
            payload = io.BytesIO()
            Image.new("RGB", (20, 12), "blue").save(payload, "PNG")
            payload.seek(0)
            return payload, "same-name.png"

        with app.app_context():
            self.assertEqual(inspect(db.engine).get_table_names(), [])
        self.assertEqual(client.get("/health").status_code, 200)
        self.assertEqual(client.get("/ready").status_code, 503)
        result = runner.invoke(args=["db", "upgrade", "332e397fc908"])
        self.assertEqual(result.exit_code, 0, result.output)
        with app.app_context():
            db.session.add(Settings(id=1, company_name="Power House Decor", phone="0123456", slogan="Keep this slogan"))
            db.session.commit()
        for args in (["db", "upgrade"], ["db", "check"], ["init-settings"], ["init-settings"]):
            result = runner.invoke(args=args)
            self.assertEqual(result.exit_code, 0, result.output)
        with app.app_context():
            renamed = db.session.get(Settings, 1)
            self.assertEqual(renamed.company_name, "Ekenedilichukwu Global Concept")
            self.assertEqual(renamed.phone, "0123456")
            self.assertEqual(renamed.slogan, "Keep this slogan")
        self.assertEqual(client.get("/ready").status_code, 200)
        for path in ("/", "/about", "/services/", "/projects", "/contact", "/quote", "/index/"):
            self.assertEqual(client.get(path).status_code, 200, path)
        self.assertIn(b"Ekenedilichukwu Global Concept", client.get("/admin/login").data)
        response = client.get("/static/image/abt.avif")
        self.assertEqual(response.status_code, 200)
        response.close()
        self.assertEqual(client.get("/admin/dashboard").status_code, 302)
        self.assertEqual(client.get("/", headers={"Host": "untrusted.invalid"}).status_code, 400)

        password = secrets.token_urlsafe(24)
        credentials = {"username": "phase2-qa-admin", "password": password}
        for expected in (0, 1):
            result = runner.invoke(
                args=["create-admin", "--username", credentials["username"]],
                input=f"{password}\n{password}\n",
            )
            self.assertEqual(result.exit_code, expected, result.output)
            self.assertNotIn(password, result.output)
        self.assertEqual(client.post("/admin/login", data=credentials).status_code, 400)
        self.assertEqual(post("/admin/login", {**credentials, "password": "wrong"}).status_code, 302)
        self.assertEqual(client.get("/admin/dashboard").status_code, 302)
        response = post("/admin/login", credentials)
        self.assertEqual(response.status_code, 302)
        self.assertIn("HttpOnly", response.headers["Set-Cookie"])
        self.assertIn("SameSite=Lax", response.headers["Set-Cookie"])
        self.assertEqual(client.get("/admin/dashboard").status_code, 200)

        service = {"title": "QA service", "category": "Electrical", "description": "Temporary"}
        self.assertEqual(post("/admin/services/add", {**service, "image": image()}).status_code, 302)
        with app.app_context():
            service_id = Service.query.one().id
        self.assertIn(b"QA service", client.get("/services/").data)
        edit_service = f"/admin/services/edit/{service_id}"
        self.assertEqual(post(edit_service, {**service, "title": "QA service updated", "image": image()}).status_code, 302)
        self.assertIn(b"QA service updated", client.get("/services/").data)
        with app.app_context():
            stored = db.session.get(Service, service_id)
            self.assertEqual(stored.image, stored.image_path)
            media = f"/media/{stored.image_path}"
        response = guest.get(media)
        self.assertEqual(response.mimetype, "image/webp")
        response.close()

        project = {"title": "QA project", "category": "Electrical", "before_image": image(), "after_image": image()}
        self.assertEqual(post("/admin/admin/projects/add", project).status_code, 302)
        with app.app_context():
            row = Project.query.one()
            project_id = row.id
            self.assertNotEqual(row.before_image, row.after_image)
        self.assertIn(b"QA project", client.get("/").data)
        self.assertIn(b"QA project", client.get("/projects").data)
        self.assertEqual(post(f"/admin/admin/projects/edit/{project_id}", {
            "title": "QA project updated", "category": "Electrical", "location": "QA",
        }).status_code, 302)
        self.assertIn(b"QA project updated", client.get("/projects").data)

        contact = {"name": "QA contact", "email": "contact@example.com", "message": "QA message"}
        self.assertEqual(post("/contact", {**contact, "email": "invalid"}, browser=guest).status_code, 400)
        self.assertEqual(post("/contact", contact, browser=guest).status_code, 302)
        self.assertIn(b"QA contact", client.get("/admin/admin/messages").data)
        quote = {
            "name": "QA quote", "email": "quote@example.com", "phone": "+123456789",
            "service_type": "Electrical", "location": "QA", "description": "QA request",
        }
        self.assertEqual(post("/quote", {**quote, "image": (io.BytesIO(b"invalid"), "file.png")}, browser=guest).status_code, 400)
        self.assertEqual(post("/quote", {**quote, "image": image()}, browser=guest).status_code, 302)
        with app.app_context():
            quote_row = QuoteRequest.query.one()
            quote_id, attachment = quote_row.id, quote_row.image_filename
            message_id = Message.query.one().id
        self.assertIn(b"QA message", client.get(f"/admin/admin/messages/{message_id}").data)
        self.assertIn(b"QA request", client.get(f"/admin/admin/quotes/{quote_id}").data)
        self.assertIn(b"QA quote", client.get("/admin/admin/quotes").data)
        self.assertEqual(sorted(p.name for p in (uploads / "quotes").iterdir()), [attachment])
        private_path = f"/admin/quotes/{quote_id}/attachment"
        self.assertEqual(guest.get(private_path).status_code, 302)
        self.assertEqual(guest.get(f"/media/{attachment}").status_code, 404)
        response = client.get(private_path)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(response.mimetype, "image/webp")
        response.close()

        settings = {"company_name": "QA branding", "phone": "0123456"}
        self.assertEqual(post("/admin/settings/update", {**settings, "instagram": "javascript:invalid"}, "/admin/settings").status_code, 400)
        self.assertEqual(post("/admin/settings/update", {**settings, "logo": image()}, "/admin/settings").status_code, 302)
        self.assertEqual(runner.invoke(args=["init-settings"]).exit_code, 0)
        self.assertIn(b"QA branding", client.get("/").data)
        self.assertIn(b"0123456", client.get("/contact").data)

        for delete, source in (
            (f"/admin/services/delete/{service_id}", "/admin/services"),
            (f"/admin/projects/delete/{project_id}", "/admin/projects"),
            (f"/admin/admin/quotes/delete/{quote_id}", "/admin/admin/quotes"),
            (f"/admin/admin/messages/delete/{message_id}", "/admin/admin/messages"),
            ("/admin/logout", "/admin/settings"),
        ):
            self.assertEqual(client.get(delete).status_code, 405)
            self.assertEqual(client.post(delete).status_code, 400)
            self.assertEqual(post(delete, {}, source).status_code, 302)
        self.assertEqual(client.get("/admin/dashboard").status_code, 302)
        with app.app_context():
            for model in (Service, Project, QuoteRequest, Message):
                self.assertEqual(model.query.count(), 0)
            self.assertEqual(Settings.query.one().company_name, "QA branding")
            self.assertNotEqual(User.query.one().password_hash, password)

        limited = app.test_client()
        for attempt in range(6):
            response = post("/admin/login", {**credentials, "password": "wrong"}, browser=limited)
            if response.status_code == 429:
                break
        self.assertEqual(response.status_code, 429)
