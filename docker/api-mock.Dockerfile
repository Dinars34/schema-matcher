FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SCHEMA_MOCK_DB=/app/data/mock.db

COPY api-mock/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY api-mock/ ./
RUN mkdir -p /app/data

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
