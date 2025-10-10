-- SQLite schema for TV+ Social Watch
-- Safe to run multiple times: uses IF NOT EXISTS

CREATE TABLE IF NOT EXISTS users (
  user_id TEXT PRIMARY KEY,
  name TEXT,
  avatar TEXT
);

CREATE TABLE IF NOT EXISTS rooms (
  room_id TEXT PRIMARY KEY,
  title TEXT,
  start_at DATETIME,
  host_id TEXT REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS catalog (
  content_id TEXT PRIMARY KEY,
  title TEXT,
  type TEXT,
  duration_min INTEGER,
  tags TEXT
);

CREATE TABLE IF NOT EXISTS expenses (
  expense_id TEXT PRIMARY KEY,
  room_id TEXT REFERENCES rooms(room_id),
  user_id TEXT REFERENCES users(user_id),
  amount REAL,
  note TEXT,
  weight REAL
);

CREATE TABLE IF NOT EXISTS emojis (
  room_id TEXT REFERENCES rooms(room_id),
  user_id TEXT REFERENCES users(user_id),
  emoji TEXT,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chat (
  room_id TEXT REFERENCES rooms(room_id),
  user_id TEXT REFERENCES users(user_id),
  message TEXT,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS candidates (
  room_id TEXT REFERENCES rooms(room_id),
  content_id TEXT REFERENCES catalog(content_id)
);

CREATE TABLE IF NOT EXISTS votes (
  room_id TEXT REFERENCES rooms(room_id),
  content_id TEXT REFERENCES catalog(content_id),
  user_id TEXT REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS sync_events (
  room_id TEXT REFERENCES rooms(room_id),
  user_id TEXT REFERENCES users(user_id),
  action TEXT,
  ts DATETIME DEFAULT CURRENT_TIMESTAMP,
  position_sec INTEGER
);
