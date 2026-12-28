# Build the React/Vite application, then serve its static bundle with FastAPI.
FROM node:20-alpine AS frontend-build
WORKDIR /app
COPY frontend/package.json ./frontend/package.json
WORKDIR /app/frontend
RUN npm install --no-audit --no-fund
COPY frontend/ ./
COPY extension/src/ /app/extension/src/
RUN npm run build

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000
WORKDIR /app
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY api/ ./api/
COPY core/ ./core/
COPY web/ ./web/
COPY data/vi_wordlist.txt ./data/vi_wordlist.txt
COPY --from=frontend-build /app/frontend/dist/ ./frontend/dist/
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2)"
CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
