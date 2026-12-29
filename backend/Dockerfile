FROM python:3.13-slim

WORKDIR /app
COPY pyproject.toml ./
COPY handfont ./handfont
RUN pip install --no-cache-dir .

ENV PORT=80
CMD ["sh", "-c", "exec uvicorn handfont.app:app --host 0.0.0.0 --port $PORT"]
