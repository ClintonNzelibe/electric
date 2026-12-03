FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --system powerhouse \
    && useradd --system --gid powerhouse powerhouse \
    && install -d -o powerhouse -g powerhouse /app/instance/uploads
COPY elec ./elec
COPY migrations ./migrations
COPY instance/config.py ./instance/config.py
COPY deploy/railway_release.py ./deploy/railway_release.py
COPY starter.py gunicorn.conf.py ./
USER powerhouse
CMD ["gunicorn", "-c", "gunicorn.conf.py", "starter:app"]
