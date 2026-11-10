FROM python:3.11-slim

WORKDIR /app

# System deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl gcc libpq-dev fonts-dejavu-core && rm -rf /var/lib/apt/lists/*

# Python deps
COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir --retries 5 --timeout 120 -r requirements.txt -c constraints.txt

# App code — cache bust: 2026-05-26-095807
COPY . .

RUN chmod +x /app/docker-entrypoint.sh

# Port
EXPOSE 8000

ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--proxy-headers", "--forwarded-allow-ips=*"]
