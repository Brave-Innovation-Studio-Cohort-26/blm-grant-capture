# Grant pipeline image. The same image runs locally under docker compose and
# on Railway as a cron job; only the environment variables differ.
FROM python:3.12-slim

# Print logs immediately and skip writing .pyc files inside the container.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /srv

# Install dependencies first so this layer is cached until requirements change.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Run as an unprivileged user rather than root.
RUN useradd --create-home pipeline
USER pipeline

CMD ["python", "-m", "app.run_pipeline"]
