import os
import time
import random
import string
from contextlib import contextmanager
from typing import Optional

import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

# Configurații din variabile de mediu (ConfigMap / Secret în Kubernetes)
DB_HOST = os.getenv("DB_HOST", "postgres")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "popcorn")
DB_USER = os.getenv("DB_USER", "popcorn")
DB_PASSWORD = os.getenv("DB_PASSWORD", "popcorn123")
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
# Moduri pentru scenariul controlat de defect: none | error | latency | unready
FAULT_MODE = os.getenv("FAULT_MODE", "none")

app = FastAPI(title="Popcorn în Acțiune API", version=APP_VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Metrici Prometheus ---
HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Numărul total de cereri HTTP",
    ["method", "endpoint", "status"],
)
HTTP_ERRORS_TOTAL = Counter(
    "http_errors_total",
    "Numărul total de erori HTTP 5xx",
    ["endpoint"],
)
HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "Durata cererilor HTTP în secunde",
    ["method", "endpoint"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)
ROOMS_CREATED_TOTAL = Counter(
    "popcorn_rooms_created_total",
    "Numărul total de camere create",
)
VOTES_TOTAL = Counter(
    "popcorn_votes_total",
    "Numărul total de voturi înregistrate",
)


@contextmanager
def get_db():
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        cursor_factory=RealDictCursor,
    )
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS rooms (
                    code VARCHAR(10) PRIMARY KEY,
                    name VARCHAR(120) NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW()
                );
                CREATE TABLE IF NOT EXISTS movies (
                    id SERIAL PRIMARY KEY,
                    room_code VARCHAR(10) REFERENCES rooms(code) ON DELETE CASCADE,
                    title VARCHAR(150) NOT NULL,
                    votes INTEGER DEFAULT 0
                );
            """)


@app.on_event("startup")
def on_startup():
    for attempt in range(10):
        try:
            init_db()
            print("Baza de date a fost inițializată cu succes.")
            return
        except Exception as e:
            print(f"Aștept baza de date (încercarea {attempt + 1}/10): {e}")
            time.sleep(2)


@app.middleware("http")
async def metrics_and_fault_middleware(request: Request, call_next):
    endpoint = request.url.path
    if endpoint in ("/metrics", "/health/live", "/health/ready"):
        return await call_next(request)

    start_time = time.time()

    # Simulare defect controlat (dacă este activat prin Helm values-incident.yaml)
    if FAULT_MODE == "latency":
        time.sleep(1.5)
    elif FAULT_MODE == "error" and random.random() < 0.6:
        HTTP_REQUESTS_TOTAL.labels(request.method, endpoint, "500").inc()
        HTTP_ERRORS_TOTAL.labels(endpoint).inc()
        HTTP_REQUEST_DURATION.labels(request.method, endpoint).observe(time.time() - start_time)
        return Response(content='{"detail":"Simulated server error"}', status_code=500, media_type="application/json")

    response = await call_next(request)
    duration = time.time() - start_time

    HTTP_REQUESTS_TOTAL.labels(request.method, endpoint, str(response.status_code)).inc()
    HTTP_REQUEST_DURATION.labels(request.method, endpoint).observe(duration)
    if response.status_code >= 500:
        HTTP_ERRORS_TOTAL.labels(endpoint).inc()

    return response


# --- Modele Pydantic ---
class RoomCreate(BaseModel):
    name: str


class MovieCreate(BaseModel):
    title: str


# --- Health & Metrics ---
@app.get("/health/live")
def health_live():
    return {"status": "alive", "version": APP_VERSION}


@app.get("/health/ready")
def health_ready():
    if FAULT_MODE == "unready":
        raise HTTPException(status_code=503, detail="Simulated readiness failure")
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
        return {"status": "ready", "version": APP_VERSION, "fault_mode": FAULT_MODE}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {e}")


@app.get("/metrics")
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


# --- API Business ---
@app.get("/api/info")
def info():
    return {"app": "Popcorn în Acțiune", "version": APP_VERSION, "fault_mode": FAULT_MODE}


@app.post("/api/rooms")
def create_room(payload: RoomCreate):
    code = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO rooms (code, name) VALUES (%s, %s) RETURNING code, name;", (code, payload.name))
            room = cur.fetchone()
    ROOMS_CREATED_TOTAL.inc()
    return room


@app.get("/api/rooms/{code}")
def get_room(code: str):
    code = code.upper()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT code, name, created_at FROM rooms WHERE code = %s;", (code,))
            room = cur.fetchone()
            if not room:
                raise HTTPException(status_code=404, detail="Camera nu a fost găsită.")
            cur.execute("SELECT id, title, votes FROM movies WHERE room_code = %s ORDER BY votes DESC, id ASC;", (code,))
            movies = cur.fetchall()

    winner = movies[0] if movies and movies[0]["votes"] > 0 else None
    return {"room": room, "movies": movies, "winner": winner}


@app.post("/api/rooms/{code}/movies")
def add_movie(code: str, payload: MovieCreate):
    code = code.upper()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT code FROM rooms WHERE code = %s;", (code,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Camera nu a fost găsită.")
            cur.execute(
                "INSERT INTO movies (room_code, title, votes) VALUES (%s, %s, 0) RETURNING id, title, votes;",
                (code, payload.title),
            )
            movie = cur.fetchone()
    return movie


@app.post("/api/rooms/{code}/movies/{movie_id}/vote")
def vote_movie(code: str, movie_id: int):
    code = code.upper()
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE movies SET votes = votes + 1 WHERE id = %s AND room_code = %s RETURNING id, title, votes;",
                (movie_id, code),
            )
            movie = cur.fetchone()
            if not movie:
                raise HTTPException(status_code=404, detail="Filmul nu a fost găsit în această cameră.")
    VOTES_TOTAL.inc()
    return movie