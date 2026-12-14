FROM python:3.14.11-alpine3.25
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN adduser -D app && mkdir /data && chown app /data
USER app
ENV DB_FILE=/data/music.db
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]