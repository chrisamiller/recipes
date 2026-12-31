# Container for Cloud Run. See docs/deploy-gcp.md.
FROM python:3.15-slim
WORKDIR /app
COPY requirements.txt requirements-cloud.txt ./
RUN pip install --no-cache-dir --prefer-binary -r requirements.txt -r requirements-cloud.txt
COPY app app
COPY static static
ENV RECIPES_DATA_DIR=/data PORT=8080 PYTHONUNBUFFERED=1
# --proxy-headers: Cloud Run terminates HTTPS, so trust its X-Forwarded-Proto (for the secure cookie).
CMD exec uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips="*"
