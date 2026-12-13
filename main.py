import secrets
from fastapi import FastAPI, HTTPException, Request
from pathlib import Path
#import psycopg2 # for when postgres is setup
import sqlite3
from pydantic import BaseModel
from contextlib import asynccontextmanager, contextmanager
from fastapi.staticfiles import StaticFiles   # put this with your imports

# Database schema for SQL
SCHEMA_FILE = Path(__file__).parent / "schemalite.sql"

# Database file used for writing
DB_FILE = "music.db"

# Declare sqlite
@contextmanager
def database():
    conn = sqlite3.connect(DB_FILE)
    try:
        with conn:          # saves changes, or undoes them on error
            yield conn
    finally:
        conn.close()

# Async manager for booting up API
@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Starting up")
    with database() as db:
        db.executescript(SCHEMA_FILE.read_text())
    print("Application ready")
    yield
    print("Shutting down")

app = FastAPI(lifespan=lifespan)

class NewSession(BaseModel):
    theme: str

def getPlayer(session_id, token, db):
    player = db.execute(
        """SELECT p.display_name, s.source, s.track_id
                FROM participants p
                LEFT JOIN submissions s ON s.participant_id = p.id
            WHERE p.token = ? AND p.session_id = ?""",
        (token, session_id),
    ).fetchone()
    return player

def getSession(session_id, db):
    session = db.execute(
        "SELECT theme, status FROM sessions WHERE id = ?",
        (session_id,),
    ).fetchone()
    if session is None:
        raise HTTPException(404, "Session not found")
    return session

@app.post("/api/sessions")
def create_session(body: NewSession):
    admin_token = secrets.token_urlsafe(24)
    session_id = secrets.token_urlsafe(6)
    with database() as db:
        db.execute(
            "INSERT INTO sessions (id, theme, admin_token) VALUES (?, ?, ?)",
            (session_id, body.theme, admin_token),
        )
    return {"id": session_id, "adminToken": admin_token}

@app.get("/api/sessions/debug/{session_id}")
def debug_session(session_id: str, request: Request):
    token = request.cookies.get(f"player_{session_id}")
    with database() as db:
        row = db.execute(
            "SELECT * FROM sessions WHERE id = ?",
            (session_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(404, "Session not found")
    return {"result": row}

@app.get("/api/sessions/{session_id}")
def get_session(session_id: str, request: Request):
    token = request.cookies.get(f"player_{session_id}")
    with database() as db:
        session = getSession(session_id, db)

        song_count = db.execute(
            """SELECT count(*)
                    FROM submissions s JOIN participants p ON p.id = s.participant_id
                WHERE p.session_id = ?""",
            (session_id,),
        ).fetchone()[0]

        player = getPlayer(session_id, token, db)

    current_player = None
    if player:
        name, source, track_id = player
        song = {"source": source, "trackId": track_id} if source else None
        current_player = {"name": name, "song": song}

    return {
        "theme": session[0],
        "status": session[1],
        "songCount": song_count,
        "me": current_player,
    }

app.mount("/", StaticFiles(directory=Path(__file__).parent / "public", html=True), name="public")
