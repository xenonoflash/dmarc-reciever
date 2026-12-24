FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

ENV DB_PATH=/data/dmarc.db \
    RAW_DIR=/data/raw \
    LISTEN_HOST=0.0.0.0 \
    LISTEN_PORT=8080

VOLUME /data
EXPOSE 8080
CMD ["python", "-m", "app.main"]
