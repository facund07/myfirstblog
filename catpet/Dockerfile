FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server ./server
COPY webapp ./webapp
ENV PORT=8080 DB_PATH=/data/catpet.db
VOLUME /data
EXPOSE 8080
CMD ["python", "-m", "server.main"]
