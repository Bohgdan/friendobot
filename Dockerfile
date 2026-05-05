FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Папка для SQLite (будет смонтирован Fly volume)
RUN mkdir -p /data

ENV DB_PATH=/data/mentor.db

CMD ["python", "bot.py"]
