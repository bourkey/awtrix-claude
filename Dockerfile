FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

WORKDIR /app

RUN adduser --uid 1000 --disabled-password --gecos "" appuser

COPY daemon/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY daemon/ .

USER appuser

EXPOSE 8080

CMD ["python", "main.py"]
