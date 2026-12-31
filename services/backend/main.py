import os
import hashlib
import re
import secrets
import asyncio
import time
import random
import string
from contextlib import contextmanager
from typing import Optional
from urllib.parse import urlsplit

import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import FastAPI, HTTPException, Request, Response, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST


# --- Configuratii Kubernetes ---
DB_HOST = os.getenv("DB_HOST", "postgres")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "popcorn")
DB_USER = os.getenv("DB_USER", "popcorn")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
APP_VERSION = os.getenv("APP_VERSION", "1.0.2")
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
    "Numarul total de cereri HTTP",
    ["method", "endpoint", "status"],
)

HTTP_ERRORS_TOTAL = Counter(
    "http_errors_total",
    "Numarul total de erori HTTP 5xx",
    ["endpoint"],
)

HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "Durata cererilor HTTP in secunde",
    ["method", "endpoint"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

ROOMS_CREATED_TOTAL = Counter(
    "popcorn_rooms_created_total",
    "Numarul total de camere create",
)

VOTES_TOTAL = Counter(
    "popcorn_votes_total",
    "Numarul total de voturi inregistrate",
)


# --- Conexiune baza de date ---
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
                SELECT pg_advisory_xact_lock(8172301);

                CREATE TABLE IF NOT EXISTS rooms (
                    code VARCHAR(10) PRIMARY KEY,
                    name VARCHAR(120) NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS movies (
                    id SERIAL PRIMARY KEY,
                    room_code VARCHAR(10)
                        REFERENCES rooms(code) ON DELETE CASCADE,
                    title VARCHAR(150) NOT NULL,
                    votes INTEGER DEFAULT 0
                );

                ALTER TABLE rooms
                    ADD COLUMN IF NOT EXISTS host_id VARCHAR(64);

                ALTER TABLE rooms
                    ADD COLUMN IF NOT EXISTS voting_closed
                    BOOLEAN NOT NULL DEFAULT FALSE;

                ALTER TABLE rooms
                    ADD COLUMN IF NOT EXISTS winner_movie_id
                    INTEGER REFERENCES movies(id) ON DELETE SET NULL;

                ALTER TABLE rooms
                    ADD COLUMN IF NOT EXISTS round_number
                    INTEGER NOT NULL DEFAULT 1;

                CREATE TABLE IF NOT EXISTS participant_votes (
                    room_code VARCHAR(10)
                        REFERENCES rooms(code) ON DELETE CASCADE,
                    participant_id VARCHAR(64) NOT NULL,
                    movie_id INTEGER NOT NULL
                        REFERENCES movies(id) ON DELETE CASCADE,
                    PRIMARY KEY (room_code, participant_id)
                );

                CREATE TABLE IF NOT EXISTS room_participants (
                    room_code VARCHAR(10)
                        REFERENCES rooms(code) ON DELETE CASCADE,
                    participant_id VARCHAR(64) NOT NULL,
                    nickname VARCHAR(40) NOT NULL,
                    joined_at TIMESTAMP NOT NULL DEFAULT NOW(),
                    PRIMARY KEY (room_code, participant_id)
                );

                ALTER TABLE movies
                    ADD COLUMN IF NOT EXISTS genre VARCHAR(50);

                ALTER TABLE movies
                    ADD COLUMN IF NOT EXISTS release_year INTEGER;

                ALTER TABLE movies
                    ADD COLUMN IF NOT EXISTS duration_minutes INTEGER;

                ALTER TABLE movies
                    ADD COLUMN IF NOT EXISTS poster_url VARCHAR(1000);

                ALTER TABLE movies
                    ADD COLUMN IF NOT EXISTS proposed_by VARCHAR(64);

                INSERT INTO room_participants
                    (room_code, participant_id, nickname)
                SELECT code, host_id, 'Gazda'
                FROM rooms
                WHERE host_id IS NOT NULL
                ON CONFLICT DO NOTHING;

                INSERT INTO room_participants
                    (room_code, participant_id, nickname)
                SELECT room_code, participant_id, 'Participant'
                FROM participant_votes
                ON CONFLICT DO NOTHING;
            """)


@app.on_event("startup")
def on_startup():
    for attempt in range(10):
        try:
            init_db()
            print("Baza de date a fost initializata cu succes.")
            return

        except Exception as e:
            print(f"Astept baza de date (incercarea {attempt + 1}/10): {e}")
            time.sleep(2)

    raise RuntimeError("Initializarea bazei de date a esuat.")


# --- Monitorizare si scenariu controlat de defect ---
@app.middleware("http")
async def metrics_and_fault_middleware(request: Request, call_next):
    endpoint = request.url.path

    if endpoint in ("/metrics", "/health/live", "/health/ready"):
        return await call_next(request)

    endpoint = re.sub(
        r"^/api/rooms/[^/]+",
        "/api/rooms/{code}",
        endpoint
    )

    endpoint = re.sub(
        r"/movies/[0-9]+(?=/|$)",
        "/movies/{movie_id}",
        endpoint
    )

    start_time = time.time()

    if FAULT_MODE == "latency":
        await asyncio.sleep(1.5)

    elif FAULT_MODE == "error" and random.random() < 0.6:
        HTTP_REQUESTS_TOTAL.labels(
            request.method, endpoint, "500"
        ).inc()

        HTTP_ERRORS_TOTAL.labels(endpoint).inc()

        HTTP_REQUEST_DURATION.labels(
            request.method, endpoint
        ).observe(time.time() - start_time)

        return Response(
            content='{"detail":"Simulated server error"}',
            status_code=500,
            media_type="application/json"
        )

    try:
        response = await call_next(request)

    except Exception:
        HTTP_REQUESTS_TOTAL.labels(
            request.method, endpoint, "500"
        ).inc()

        HTTP_ERRORS_TOTAL.labels(endpoint).inc()

        HTTP_REQUEST_DURATION.labels(
            request.method, endpoint
        ).observe(time.time() - start_time)

        raise

    duration = time.time() - start_time

    HTTP_REQUESTS_TOTAL.labels(
        request.method,
        endpoint,
        str(response.status_code)
    ).inc()

    HTTP_REQUEST_DURATION.labels(
        request.method, endpoint
    ).observe(duration)

    if response.status_code >= 500:
        HTTP_ERRORS_TOTAL.labels(endpoint).inc()

    return response


# --- Modele Pydantic ---
class RoomCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    nickname: str = Field(default="Gazda", min_length=1, max_length=40)


class RoomJoin(BaseModel):
    nickname: str = Field(min_length=1, max_length=40)


class RoundAction(BaseModel):
    round_number: int = Field(ge=1)


class MovieCreate(RoundAction):
    title: str = Field(min_length=1, max_length=150)
    genre: Optional[str] = Field(default=None, max_length=50)
    release_year: Optional[int] = Field(default=None, ge=1888, le=2100)
    duration_minutes: Optional[int] = Field(default=None, ge=1, le=1000)
    poster_url: Optional[str] = Field(default=None, max_length=1000)


class WinnerChoice(RoundAction):
    movie_id: int = Field(gt=0)


# --- Health checks ---
@app.get("/health/live")
def health_live():
    return {
        "status": "alive",
        "version": APP_VERSION
    }


@app.get("/health/ready")
def health_ready():
    if FAULT_MODE == "unready":
        raise HTTPException(
            status_code=503,
            detail="Simulated readiness failure"
        )

    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")

        return {
            "status": "ready",
            "version": APP_VERSION,
            "fault_mode": FAULT_MODE
        }

    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"Database unavailable: {e}"
        )


@app.get("/metrics")
def metrics():
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST
    )


@app.get("/api/info")
def info():
    return {
        "app": "Popcorn în Acțiune",
        "version": APP_VERSION,
        "fault_mode": FAULT_MODE
    }


# --- Functii auxiliare ---
def participant_key(token: Optional[str], required=True):
    if token is None and not required:
        return None

    if not token or not re.fullmatch(r"[a-f0-9]{64}", token):
        raise HTTPException(
            status_code=400,
            detail="Identificator de participant invalid."
        )

    return hashlib.sha256(token.encode("ascii")).hexdigest()


def clean_text(value):
    value = value.strip()

    if not value:
        raise HTTPException(
            status_code=400,
            detail="Textul nu poate fi gol."
        )

    return value


def lock_room(cur, code):
    cur.execute("""
        SELECT code, name, created_at, host_id,
               voting_closed, winner_movie_id, round_number
        FROM rooms
        WHERE code = %s
        FOR UPDATE
    """, (code.upper(),))

    room = cur.fetchone()

    if not room:
        raise HTTPException(
            status_code=404,
            detail="Camera nu a fost gasita."
        )

    return room


def check_round(room, round_number):
    if not room["host_id"]:
        raise HTTPException(
            status_code=409,
            detail="Camera veche este doar pentru consultare."
        )

    if room["round_number"] != round_number:
        raise HTTPException(
            status_code=409,
            detail="Runda s-a schimbat. Reincarca rezultatele."
        )


def require_host(room, key):
    if not room["host_id"] or room["host_id"] != key:
        raise HTTPException(
            status_code=403,
            detail="Doar gazda poate efectua aceasta actiune."
        )


def require_open(room):
    if room["voting_closed"]:
        raise HTTPException(
            status_code=409,
            detail="Votarea a fost inchisa."
        )


# --- Inregistrare participanti ---
def register_participant(cur, code, key, nickname):
    cur.execute("""
        INSERT INTO room_participants
            (room_code, participant_id, nickname)
        VALUES (%s, %s, %s)
        ON CONFLICT (room_code, participant_id)
        DO UPDATE SET nickname = EXCLUDED.nickname
    """, (code, key, clean_text(nickname)))


def ensure_participant(cur, code, key):
    cur.execute("""
        INSERT INTO room_participants
            (room_code, participant_id, nickname)
        VALUES (%s, %s, 'Participant')
        ON CONFLICT DO NOTHING
    """, (code, key))


# --- Validare link afis ---
def validate_poster(value):
    if not value or not value.strip():
        return None

    value = value.strip()

    try:
        parts = urlsplit(value)

        if (
            parts.scheme != "https"
            or not parts.hostname
            or parts.username
            or parts.password
            or any(c.isspace() for c in value)
        ):
            raise ValueError()

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Afisul trebuie sa fie o adresa HTTPS valida."
        )

    return value


# --- Preluare filme ---
def get_movies(cur, room):
    cur.execute("""
        SELECT m.id, m.title,
            CASE WHEN %s
                 THEN COALESCE(m.votes, 0)
                 ELSE COUNT(v.participant_id)::integer
            END AS votes,
            m.genre,
            m.release_year,
            m.duration_minutes,
            m.poster_url,
            p.nickname AS proposed_by_name,
            m.proposed_by

        FROM movies m

        LEFT JOIN participant_votes v
            ON v.room_code = m.room_code
            AND v.movie_id = m.id

        LEFT JOIN room_participants p
            ON p.room_code = m.room_code
            AND p.participant_id = m.proposed_by

        WHERE m.room_code = %s

        GROUP BY m.id, p.nickname
        ORDER BY votes DESC, m.id ASC

    """, (room["host_id"] is None, room["code"]))

    return cur.fetchall()


def leaders(movies):
    if not movies or movies[0]["votes"] == 0:
        return []

    return [
        movie for movie in movies
        if movie["votes"] == movies[0]["votes"]
    ]


# --- Creare camera ---
@app.post("/api/rooms")
def create_room(
    payload: RoomCreate,
    x_participant_id: Optional[str] = Header(None)
):
    key = participant_key(x_participant_id)
    name = clean_text(payload.name)

    with get_db() as conn:
        with conn.cursor() as cur:
            for _ in range(10):
                code = "".join(
                    secrets.choice(
                        string.ascii_uppercase + string.digits
                    )
                    for _ in range(6)
                )

                cur.execute("""
                    INSERT INTO rooms (code, name, host_id)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (code) DO NOTHING
                    RETURNING code, name
                """, (code, name, key))

                room = cur.fetchone()

                if room:
                    register_participant(
                        cur, code, key, payload.nickname
                    )
                    break

            else:
                raise HTTPException(
                    status_code=503,
                    detail="Nu s-a putut genera un cod."
                )

    ROOMS_CREATED_TOTAL.inc()

    return room


# --- Intrare in camera cu nickname ---
@app.post("/api/rooms/{code}/join")
def join_room(
    code: str,
    payload: RoomJoin,
    x_participant_id: Optional[str] = Header(None)
):
    key = participant_key(x_participant_id)

    with get_db() as conn:
        with conn.cursor() as cur:
            room = lock_room(cur, code)

            if room["host_id"] is not None:
                register_participant(
                    cur,
                    room["code"],
                    key,
                    payload.nickname
                )

    return {"code": room["code"]}


# --- Informatii camera si participanti ---
@app.get("/api/rooms/{code}")
def get_room(
    code: str,
    x_participant_id: Optional[str] = Header(None)
):
    key = participant_key(
        x_participant_id,
        required=False
    )

    with get_db() as conn:
        with conn.cursor() as cur:

            cur.execute(
                "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
            )

            cur.execute("""
                SELECT code, name, created_at, host_id,
                       voting_closed, winner_movie_id, round_number
                FROM rooms
                WHERE code = %s
            """, (code.upper(),))

            room = cur.fetchone()

            if not room:
                raise HTTPException(
                    status_code=404,
                    detail="Camera nu a fost gasita."
                )

            movies = get_movies(cur, room)
            selected = None

            if key and room["host_id"]:
                cur.execute("""
                    SELECT movie_id
                    FROM participant_votes
                    WHERE room_code = %s
                    AND participant_id = %s
                """, (room["code"], key))

                row = cur.fetchone()
                selected = row["movie_id"] if row else None

            cur.execute("""
                SELECT p.nickname,
                       (p.participant_id = %s) AS is_host,
                       (p.participant_id = %s) AS is_me,
                       (v.movie_id IS NOT NULL) AS has_voted

                FROM room_participants p

                LEFT JOIN participant_votes v
                    ON p.room_code = v.room_code
                    AND p.participant_id = v.participant_id

                WHERE p.room_code = %s

                ORDER BY is_host DESC,
                         p.joined_at,
                         p.participant_id

            """, (
                room["host_id"],
                key,
                room["code"]
            ))

            participants = cur.fetchall()

    total_votes = sum(m["votes"] for m in movies)

    for m in movies:
        owner = m.pop("proposed_by")

        m["can_delete"] = bool(
            key
            and room["host_id"]
            and not room["voting_closed"]
            and total_votes == 0
            and (
                key == room["host_id"]
                or key == owner
            )
        )

    top = leaders(movies)
    winner = None

    if room["voting_closed"]:
        winner = next(
            (
                m for m in movies
                if m["id"] == room["winner_movie_id"]
            ),
            None
        )

    elif len(top) == 1:
        winner = top[0]

    return {
        "room": {
            "code": room["code"],
            "name": room["name"],
            "created_at": room["created_at"],
            "voting_closed": room["voting_closed"],
            "round_number": room["round_number"],
            "legacy": room["host_id"] is None
        },
        "movies": movies,
        "winner": winner,
        "is_host": bool(
            key and room["host_id"] == key
        ),
        "my_vote": selected,
        "participants": participants,
        "participant_count": len(participants),
        "voted_count": sum(
            1 for p in participants
            if p["has_voted"]
        ),
        "tie_candidates": (
            top
            if len(top) > 1 and not room["winner_movie_id"]
            else []
        )
    }


# --- Adaugare film cu detalii ---
@app.post("/api/rooms/{code}/movies")
def add_movie(
    code: str,
    payload: MovieCreate,
    x_participant_id: Optional[str] = Header(None)
):
    key = participant_key(x_participant_id)

    title = clean_text(payload.title)
    poster = validate_poster(payload.poster_url)

    with get_db() as conn:
        with conn.cursor() as cur:
            room = lock_room(cur, code)

            check_round(room, payload.round_number)
            require_open(room)

            ensure_participant(
                cur, room["code"], key
            )

            cur.execute("""
                INSERT INTO movies (
                    room_code,
                    title,
                    votes,
                    genre,
                    release_year,
                    duration_minutes,
                    poster_url,
                    proposed_by
                )
                VALUES (%s, %s, 0, %s, %s, %s, %s, %s)
                RETURNING id, title, votes

            """, (
                room["code"],
                title,
                (payload.genre or "").strip() or None,
                payload.release_year,
                payload.duration_minutes,
                poster,
                key
            ))

            movie = cur.fetchone()

    return movie


# --- Stergere film ---
@app.post("/api/rooms/{code}/movies/{movie_id}/delete")
def delete_movie(
    code: str,
    movie_id: int,
    payload: RoundAction,
    x_participant_id: Optional[str] = Header(None)
):
    key = participant_key(x_participant_id)

    with get_db() as conn:
        with conn.cursor() as cur:
            room = lock_room(cur, code)

            check_round(room, payload.round_number)
            require_open(room)

            cur.execute("""
                SELECT proposed_by
                FROM movies
                WHERE id = %s
                AND room_code = %s
            """, (movie_id, room["code"]))

            movie = cur.fetchone()

            if not movie:
                raise HTTPException(
                    status_code=404,
                    detail="Filmul nu a fost gasit."
                )

            if (
                key != room["host_id"]
                and key != movie["proposed_by"]
            ):
                raise HTTPException(
                    status_code=403,
                    detail="Doar gazda sau autorul propunerii poate sterge filmul."
                )

            cur.execute("""
                SELECT 1
                FROM participant_votes
                WHERE room_code = %s
                LIMIT 1
            """, (room["code"],))

            if cur.fetchone():
                raise HTTPException(
                    status_code=409,
                    detail="Filmele pot fi sterse doar inainte de primul vot al rundei."
                )

            cur.execute("""
                DELETE FROM movies
                WHERE id = %s
                AND room_code = %s
            """, (movie_id, room["code"]))

    return {"deleted": True}


# --- Inregistrare sau schimbare vot ---
@app.post("/api/rooms/{code}/movies/{movie_id}/vote")
def vote_movie(
    code: str,
    movie_id: int,
    payload: RoundAction,
    x_participant_id: Optional[str] = Header(None)
):
    key = participant_key(x_participant_id)
    registered = False

    with get_db() as conn:
        with conn.cursor() as cur:
            room = lock_room(cur, code)

            check_round(room, payload.round_number)
            require_open(room)

            ensure_participant(
                cur, room["code"], key
            )

            cur.execute("""
                SELECT id, title
                FROM movies
                WHERE id = %s
                AND room_code = %s
            """, (movie_id, room["code"]))

            if not cur.fetchone():
                raise HTTPException(
                    status_code=404,
                    detail="Filmul nu a fost gasit in aceasta camera."
                )

            cur.execute("""
                SELECT movie_id
                FROM participant_votes
                WHERE room_code = %s
                AND participant_id = %s
            """, (room["code"], key))

            previous = cur.fetchone()

            if not previous or previous["movie_id"] != movie_id:
                cur.execute("""
                    INSERT INTO participant_votes
                        (room_code, participant_id, movie_id)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (room_code, participant_id)
                    DO UPDATE SET movie_id = EXCLUDED.movie_id
                """, (
                    room["code"],
                    key,
                    movie_id
                ))

                cur.execute("""
                    UPDATE movies m
                    SET votes = (
                        SELECT COUNT(*)::integer
                        FROM participant_votes p
                        WHERE p.room_code = m.room_code
                        AND p.movie_id = m.id
                    )
                    WHERE m.room_code = %s
                    AND m.id IN (%s, %s)
                """, (
                    room["code"],
                    movie_id,
                    previous["movie_id"] if previous else movie_id
                ))

                registered = True

            cur.execute("""
                SELECT id, title, votes
                FROM movies
                WHERE id = %s
            """, (movie_id,))

            movie = cur.fetchone()

    if registered:
        VOTES_TOTAL.inc()

    return movie


# --- Inchidere votare ---
@app.post("/api/rooms/{code}/close")
def close_voting(
    code: str,
    payload: RoundAction,
    x_participant_id: Optional[str] = Header(None)
):
    key = participant_key(x_participant_id)

    with get_db() as conn:
        with conn.cursor() as cur:
            room = lock_room(cur, code)

            require_host(room, key)
            check_round(room, payload.round_number)
            require_open(room)

            top = leaders(
                get_movies(cur, room)
            )

            if not top:
                raise HTTPException(
                    status_code=409,
                    detail="Inregistreaza cel putin un vot inainte de inchidere."
                )

            winner_id = (
                top[0]["id"]
                if len(top) == 1
                else None
            )

            cur.execute("""
                UPDATE rooms
                SET voting_closed = TRUE,
                    winner_movie_id = %s
                WHERE code = %s
            """, (winner_id, room["code"]))

    return {
        "voting_closed": True,
        "tie": len(top) > 1
    }


# --- Rezolvare egalitate ---
@app.post("/api/rooms/{code}/winner")
def choose_winner(
    code: str,
    payload: WinnerChoice,
    x_participant_id: Optional[str] = Header(None)
):
    key = participant_key(x_participant_id)

    with get_db() as conn:
        with conn.cursor() as cur:
            room = lock_room(cur, code)

            require_host(room, key)
            check_round(room, payload.round_number)

            if (
                not room["voting_closed"]
                or room["winner_movie_id"] is not None
            ):
                raise HTTPException(
                    status_code=409,
                    detail="Nu exista o egalitate de rezolvat."
                )

            top = leaders(
                get_movies(cur, room)
            )

            if (
                len(top) < 2
                or payload.movie_id not in {m["id"] for m in top}
            ):
                raise HTTPException(
                    status_code=400,
                    detail="Alege unul dintre filmele aflate la egalitate."
                )

            cur.execute("""
                UPDATE rooms
                SET winner_movie_id = %s
                WHERE code = %s
            """, (
                payload.movie_id,
                room["code"]
            ))

    return {
        "winner_movie_id": payload.movie_id
    }


# --- Incepere runda noua ---
@app.post("/api/rooms/{code}/new-round")
def new_round(
    code: str,
    payload: RoundAction,
    x_participant_id: Optional[str] = Header(None)
):
    key = participant_key(x_participant_id)

    with get_db() as conn:
        with conn.cursor() as cur:
            room = lock_room(cur, code)

            require_host(room, key)
            check_round(room, payload.round_number)

            if (
                not room["voting_closed"]
                or room["winner_movie_id"] is None
            ):
                raise HTTPException(
                    status_code=409,
                    detail="Finalizeaza runda inainte de a incepe alta."
                )

            cur.execute("""
                DELETE FROM participant_votes
                WHERE room_code = %s
            """, (room["code"],))

            cur.execute("""
                UPDATE movies
                SET votes = 0
                WHERE room_code = %s
            """, (room["code"],))

            cur.execute("""
                UPDATE rooms
                SET voting_closed = FALSE,
                    winner_movie_id = NULL,
                    round_number = round_number + 1
                WHERE code = %s
                RETURNING round_number
            """, (room["code"],))

            result = cur.fetchone()

    return result