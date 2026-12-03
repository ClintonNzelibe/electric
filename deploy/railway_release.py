"""Railway release and startup commands. Run inside the application image."""
import os
import pwd
import subprocess
import sys
from pathlib import Path


def migrate():
    migration_url = os.environ.get("MIGRATION_MYSQL_URL")
    if not migration_url:
        raise SystemExit("Set MIGRATION_MYSQL_URL to the schema migration account.")
    env = {**os.environ, "MYSQL_URL": migration_url}
    flask = [sys.executable, "-m", "flask", "--app", "elec:create_app"]
    subprocess.run([*flask, "db", "upgrade"], env=env, check=True)
    subprocess.run([*flask, "init-settings"], env=env, check=True)


def start():
    mount = Path("/app/instance/uploads")
    if os.environ.get("RAILWAY_VOLUME_MOUNT_PATH") != str(mount):
        raise SystemExit(f"Attach a Railway media volume at {mount}.")
    if os.environ.get("UPLOAD_ROOT") != str(mount):
        raise SystemExit(f"Set UPLOAD_ROOT to {mount}.")
    if os.getuid() == 0:
        app = pwd.getpwnam("powerhouse")
        os.chown(mount, app.pw_uid, app.pw_gid)
        os.chmod(mount, 0o700)
        os.initgroups(app.pw_name, app.pw_gid)
        os.setgid(app.pw_gid)
        os.setuid(app.pw_uid)
    if not os.access(mount, os.W_OK | os.X_OK):
        raise SystemExit("The Railway media volume is not writable by the application.")
    os.environ.pop("MIGRATION_MYSQL_URL", None)
    os.execvp("gunicorn", ["gunicorn", "-c", "gunicorn.conf.py", "starter:app"])


if __name__ == "__main__":
    if sys.argv[1:] == ["migrate"]:
        migrate()
    elif sys.argv[1:] == ["start"]:
        start()
    else:
        raise SystemExit("Expected migrate or start.")
