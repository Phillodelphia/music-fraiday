CREATE TABLE IF NOT EXISTS sessions (
  id          TEXT PRIMARY KEY,
  theme       TEXT NOT NULL,
  status      TEXT NOT NULL DEFAULT 'submitting'
              CHECK (status IN ('submitting', 'voting', 'results')),
  admin_token TEXT NOT NULL,
  created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS participants (
  id           INTEGER PRIMARY KEY,
  session_id   TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  display_name TEXT NOT NULL,
  token        TEXT NOT NULL UNIQUE,
  UNIQUE (session_id, display_name)
);

-- One song per participant. Sending a new link replaces the old one.
CREATE TABLE IF NOT EXISTS submissions (
  id             INTEGER PRIMARY KEY,
  participant_id INTEGER NOT NULL UNIQUE REFERENCES participants(id) ON DELETE CASCADE,
  source         TEXT NOT NULL,
  track_id       TEXT NOT NULL,   -- for "other" this is the full URL
  title          TEXT,
  artist         TEXT,
  thumbnail      TEXT,
  position       INTEGER
);

CREATE TABLE IF NOT EXISTS votes (
  session_id    TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  voter_id      INTEGER NOT NULL REFERENCES participants(id) ON DELETE CASCADE,
  submission_id INTEGER NOT NULL REFERENCES submissions(id) ON DELETE CASCADE,
  UNIQUE (session_id, voter_id)
);