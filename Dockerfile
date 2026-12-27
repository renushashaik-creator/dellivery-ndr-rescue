FROM python:3.12-slim
WORKDIR /app
COPY . /app
ENV PORT=8080 DB_PATH=/data/pilot.sqlite3 PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["python", "app.py"]
