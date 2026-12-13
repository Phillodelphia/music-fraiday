import secrets
import random
from fastapi import FastAPI, HTTPException, Request, Response, Header
from pathlib import Path
#import psycopg2 # for when postgres is setup
import sqlite3
from pydantic import BaseModel
from contextlib import asynccontextmanager, contextmanager
from fastapi.staticfiles import StaticFiles   # put this with your imports
from fastapi.responses import JSONResponse

from links import parse_link
from songinfo import fetch_info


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

class JoinRequest(BaseModel):
    name: str

class SongRequest(BaseModel):
    url: str

class VoteRequest(BaseModel):
    position: int

def getPlayer(session_id, token, db):
    player = db.execute(
        """SELECT p.id, p.display_name, s.source, s.track_id
                FROM participants p
                LEFT JOIN submissions s ON s.participant_id = p.id
            WHERE p.token = ? AND p.session_id = ?""",
        (token, session_id),
    ).fetchone()
    return player

def getSession(session_id, db):
    session = db.execute(
        "SELECT theme, status, admin_token FROM sessions WHERE id = ?",
        (session_id,),
    ).fetchone()
    if session is None:
        raise HTTPException(404, "Session not found")
    return session

@app.exception_handler(HTTPException)
def http_error(request: Request, exc: HTTPException):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code)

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
        _, name, source, track_id = player
        song = {"source": source, "trackId": track_id} if source else None
        current_player = {"name": name, "song": song}

    return {
        "theme": session[0],
        "status": session[1],
        "songCount": song_count,
        "me": current_player,
    }

@app.post("/api/sessions/{session_id}/join")
def join_session(session_id: str, body: JoinRequest, request: Request, response: Response):
    name = body.name.strip()[:30]
    if not name:
        raise HTTPException(400, "Enter a username")
    
    token = request.cookies.get(f"player_{session_id}")
    with database() as db:
        session = getSession(session_id, db)
        player = getPlayer(session_id, token, db)
        if player:
            raise HTTPException(409, "You have already joined") 

        new_token = secrets.token_urlsafe(24)
        result = db.execute(
            """INSERT INTO participants (session_id, display_name, token)
               VALUES (?, ?, ?)
               ON CONFLICT (session_id, display_name) DO NOTHING""",
            (session_id, name, new_token),
        )
        if result.rowcount == 0:
            raise HTTPException(409, "That name is taken")

    response.set_cookie(
        f"player_{session_id}", new_token,
        httponly=True, samesite="lax", max_age=7 * 24 * 60 * 60,
    )
    return {"name": name}

@app.get("/api/sessions/{session_id}/songs")
def get_songs(session_id: str, request: Request):
    token = request.cookies.get(f"player_{session_id}")
    with database() as db:
        session = getSession(session_id, db)
        if session[1] == "submitting":
            raise HTTPException(409, "Not able to list all songs during submission phase")
        player = getPlayer(session_id, token, db)
        songs = db.execute(
            """SELECT s.id, s.position, s.source, s.track_id,
                      s.title, s.artist, s.thumbnail, s.participant_id
                 FROM submissions s JOIN participants p ON p.id = s.participant_id
                WHERE p.session_id = ?
                ORDER BY s.position""",
            (session_id,),
        ).fetchall()

        voted_id = None
        if player:
            vote = db.execute(
                "SELECT submission_id FROM votes WHERE voter_id = ?",
                (player[0],),
            ).fetchone()
            if vote:
                voted_id = vote[0]

    return [
        {
            "position": position,
            "source": source,
            "trackId": track_id,
            "title": title,
            "artist": artist,
            "thumbnail": thumbnail,
            "mine": player is not None and participant_id == player[0],
            "voted": song_id == voted_id,
        }
        for song_id, position, source, track_id, title, artist, thumbnail, participant_id in songs
    ]

@app.put("/api/sessions/{session_id}/song")
def add_song(session_id: str, body: SongRequest, request: Request):
    token = request.cookies.get(f"player_{session_id}")
    with database() as db:
        session = getSession(session_id, db)
        player = getPlayer(session_id, token, db)
        if not player:
            raise HTTPException(401, "Join the session first")
        if session[1] != "submitting":
            raise HTTPException(409, "Submission phase has ended.")
        song = parse_link(body.url)
        if song is None:
            raise HTTPException(400, "URL could not be parsed")
        source, track_id = song
        info = fetch_info(source, track_id)
        db.execute(
            """INSERT INTO submissions
                      (participant_id, source, track_id, title, artist, thumbnail)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT (participant_id) DO UPDATE SET
                      source = excluded.source, track_id = excluded.track_id,
                      title = excluded.title, artist = excluded.artist,
                      thumbnail = excluded.thumbnail""",
            (player[0], source, track_id, info["title"], info["artist"], info["thumbnail"]),
        )
    return {"source": source, "trackId": track_id}

@app.post("/api/sessions/{session_id}/end-submissions")
def end_submissions(session_id: str, x_admin_token: str = Header()):
    with database() as db:
        session = getSession(session_id, db)
        if not secrets.compare_digest(session[2], x_admin_token):
            raise HTTPException(403, "Wrong admin token")
        if session[1] != "submitting":
            raise HTTPException(409, "Submissions have already ended")
        ids = [row[0] for row in db.execute(
            """SELECT s.id
                 FROM submissions s JOIN participants p ON p.id = s.participant_id
                WHERE p.session_id = ?""",
            (session_id,),
        )]
        random.shuffle(ids)
        for position, submission_id in enumerate(ids, start=1):
            db.execute(
                "UPDATE submissions SET position = ? WHERE id = ?",
                (position, submission_id),
            )
        db.execute(
            "UPDATE sessions SET status = 'voting' WHERE id = ?",
            (session_id,),
        )
        return {"status": "voting"}


@app.post("/api/sessions/{session_id}/end-voting")
def end_voting(session_id: str, x_admin_token: str = Header()):
    with database() as db:
        session = getSession(session_id, db)
        if not secrets.compare_digest(session[2], x_admin_token):
            raise HTTPException(403, "Wrong admin token")
        if session[1] != "voting":
            raise HTTPException(409, "voting have already ended or not started yet")
        db.execute(
            "UPDATE sessions SET status = 'results' WHERE id = ?",
            (session_id,),
        )
        return {"status": "results"}

@app.put("/api/sessions/{session_id}/vote")
def add_vote(session_id: str, body: VoteRequest, request: Request):
    token = request.cookies.get(f"player_{session_id}")
    with database() as db:
        session = getSession(session_id, db)
        if session[1] != "voting":
            raise HTTPException(409, "ERROR: Session is not in voting phase")
        player = getPlayer(session_id, token, db)
        if not player:
            raise HTTPException(401, "ERROR: No user found")
        song = db.execute(
            """SELECT s.id, s.participant_id
                 FROM submissions s JOIN participants p ON p.id = s.participant_id
                WHERE p.session_id = ? AND s.position = ?""",
            (session_id, body.position),
        ).fetchone()
        if song is None:
            raise HTTPException(404, "ERROR: Song not found")
        if song[1] == player[0]:
            raise HTTPException(409, "ERROR: Player is not able to vote for themselves")
        db.execute(
            """INSERT INTO votes (session_id, voter_id, submission_id)
               VALUES (?, ?, ?)
               ON CONFLICT (session_id, voter_id)
               DO UPDATE SET submission_id = excluded.submission_id""",
            (session_id, player[0], song[0]),
        )
        return {"position": body.position}

@app.get("/api/sessions/{session_id}/results")
def get_results(session_id: str):
    with database() as db:
        session = getSession(session_id, db)
        if session[1] != "results":
            raise HTTPException(409, "Results not available yet")
        result = db.execute(
            """SELECT s.position, s.source, s.track_id, s.title, s.artist, s.thumbnail,
                      p.display_name, count(v.voter_id) AS votes
                 FROM submissions s
                 JOIN participants p ON p.id = s.participant_id
                 LEFT JOIN votes v ON v.submission_id = s.id
                WHERE p.session_id = ?
                GROUP BY s.id, p.display_name
                ORDER BY votes DESC, s.position""",
            (session_id,),
        ).fetchall()

    return [
        {
            "position": position,
            "source": source,
            "trackId": track_id,
            "title": title,
            "artist": artist,
            "thumbnail": thumbnail,
            "name": name,
            "votes": votes,
        }
        for position, source, track_id, title, artist, thumbnail, name, votes in result
    ]

app.mount("/", StaticFiles(directory=Path(__file__).parent / "public", html=True), name="public")
