FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY health ./health
RUN pip install --no-cache-dir .
COPY scripts ./scripts
COPY sql ./sql
CMD ["uvicorn", "health.main:app", "--host", "0.0.0.0", "--port", "8000"]
