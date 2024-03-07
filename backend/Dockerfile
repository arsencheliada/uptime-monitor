FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
# The same image runs three roles (see docker-compose.yml): api, scheduler, worker.
CMD ["sh", "-c", "flask --app app:create_app init-db && gunicorn 'app:create_app()' --bind 0.0.0.0:8000"]
