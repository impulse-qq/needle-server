FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=9000 \
    NEEDLE_TELEMETRY=0 \
    TOOLS_PATH=/app/config/tools.json

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY config ./config

EXPOSE 9000

CMD ["sh", "-c", "python -m app.main"]

