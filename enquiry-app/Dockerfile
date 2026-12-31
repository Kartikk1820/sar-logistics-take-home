# SAR enquiry tracker: one image, one URL. Angular is built, then served by Django (WhiteNoise) next to the API.
# Build context is the enquiry-app/ folder.

# ---- 1. Build the Angular app ----
FROM node:24-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npx ng build --configuration production

# ---- 2. Django API + static frontend ----
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_DEBUG=false
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ backend/
COPY --from=web /web/dist/frontend/browser frontend/dist/frontend/browser
WORKDIR /app/backend
RUN DJANGO_SECRET_KEY=collectstatic-only python manage.py collectstatic --noinput
EXPOSE 8000
# On every start: apply migrations, create the demo accounts and demo enquiries if the
# database is empty (existing enquiries are never overwritten), then serve.
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py seed_demo --if-empty && gunicorn config.wsgi --bind 0.0.0.0:${PORT:-8000} --workers 2 --timeout 60"]
