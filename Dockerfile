# Một image cho mọi dịch vụ ứng dụng (recorder, processor, daily, api, dashboard); lệnh chạy đặt trong docker-compose.
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

COPY requirements.txt requirements-app.txt ./
RUN pip install --no-cache-dir -r requirements-app.txt

COPY src ./src
COPY scripts ./scripts
COPY config ./config
COPY assets ./assets
COPY .streamlit ./.streamlit

CMD ["python", "-m", "scripts.run_recorder"]
