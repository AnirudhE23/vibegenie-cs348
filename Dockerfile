FROM node:22-slim AS frontend-build
WORKDIR /frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY api.py library_db.py database.py config.py recommendation_system.py spotify_auth.py ./
COPY recommendations_service.py import_service.py spotify_utils.py reccobeats_utils.py ./
COPY models/ ./models/
COPY best_music_autoencoder.h5 music_encoder.h5 scaler_bounded.pkl scaler_unbounded.pkl \
     song_embeddings.npy track_ids.npy song_metadata.csv ./
COPY --from=frontend-build /frontend/dist ./frontend/dist

EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn api:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1 --proxy-headers --forwarded-allow-ips='*' --no-access-log"]
