from contextlib import contextmanager
from uuid import uuid4

from email_validator import EmailNotValidError, validate_email
from flask import current_app, request
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.exceptions import BadRequest

from elec import db


def form_fields(limits, *, required=True):
    values = {}
    for name, limit in limits.items():
        value = request.form.get(name, "").strip()
        if (required and not value) or len(value) > limit:
            raise BadRequest(f"Check the {name.replace('_', ' ')} field.")
        if name == "email" and value:
            try:
                value = validate_email(value, check_deliverability=False).normalized
            except EmailNotValidError:
                raise BadRequest("Enter a valid email address.") from None
            if len(value) > limit:
                raise BadRequest("The email address is too long.")
        values[name] = value
    return values


@contextmanager
def save_changes():
    """Keep new files only when their database references are committed."""
    created = []

    def upload(field, collection="public"):
        file = request.files.get(field)
        if not file or not file.filename:
            return None
        directory = current_app.config["UPLOAD_ROOT"] / collection
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{uuid4().hex}.webp"
        try:
            with Image.open(file.stream, formats=("JPEG", "PNG", "GIF", "WEBP", "AVIF")) as image:
                if image.width * image.height > 16_000_000:
                    raise BadRequest("Images must contain at most 16 megapixels.")
                cleaned = ImageOps.exif_transpose(image).convert("RGBA")
                cleaned.info.clear()
                with path.open("xb") as target:
                    created.append(path)
                    cleaned.save(target, format="WEBP", quality=90)
        except (UnidentifiedImageError, Image.DecompressionBombError, SyntaxError, ValueError):
            raise BadRequest("Upload a valid JPEG, PNG, GIF, WebP or AVIF image.") from None
        except OSError as error:
            if error.errno is not None:
                raise
            raise BadRequest("The image could not be decoded.") from None
        return path.name

    try:
        yield upload
        db.session.commit()
    except Exception:
        db.session.rollback()
        for path in created:
            path.unlink(missing_ok=True)
        raise
