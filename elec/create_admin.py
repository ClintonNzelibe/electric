import click
from flask.cli import with_appcontext
from sqlalchemy.exc import IntegrityError

from elec import db
from elec.model import Settings, User


@click.command("create-admin")
@click.option("--username", prompt=True)
@with_appcontext
def create_admin(username):
    username = username.strip()
    if not 1 <= len(username) <= 150:
        raise click.ClickException("Enter a username between 1 and 150 characters.")
    password = click.prompt("Password", hide_input=True, confirmation_prompt=True)
    if len(password) < 12 or len(password.encode("utf-8")) > 72:
        raise click.ClickException("Use at least 12 characters and at most 72 UTF-8 bytes.")
    admin = User(username=username)
    admin.set_password(password)
    db.session.add(admin)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise click.ClickException("The username is already in use.") from None
    click.echo("Administrator created.")


@click.command("init-settings")
@with_appcontext
def init_settings():
    if db.session.get(Settings, 1) is None:
        db.session.add(Settings(
            id=1,
            company_name="Ekenedilichukwu Global Concept",
            slogan="We Power Your Space With Style",
            about_text="Professional Electrical Installation, CCTV Security, Solar Panels, and Interior Decoration.",
        ))
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            if db.session.get(Settings, 1) is None:
                raise
    click.echo("Site settings initialized.")
