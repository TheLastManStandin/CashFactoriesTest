-- Эталонная схема первой версии для новой базы SQLite.
PRAGMA foreign_keys = ON;
BEGIN;
CREATE TABLE profile (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  birth_date TEXT NOT NULL,
  selected_date TEXT NOT NULL
);
CREATE TABLE interest (
  id TEXT PRIMARY KEY NOT NULL,
  label TEXT NOT NULL UNIQUE,
  keywords TEXT NOT NULL
);
CREATE TABLE profile_interest (
  profile_id INTEGER NOT NULL REFERENCES profile(id),
  interest_id TEXT NOT NULL REFERENCES interest(id),
  PRIMARY KEY (profile_id, interest_id)
);
CREATE TABLE habit (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL CHECK (length(trim(name)) > 0),
  starts_on TEXT NOT NULL
);
CREATE TABLE habit_request (
  request_id TEXT PRIMARY KEY NOT NULL,
  habit_id INTEGER NOT NULL UNIQUE REFERENCES habit(id)
);
CREATE TABLE completion (
  habit_id INTEGER NOT NULL REFERENCES habit(id),
  day TEXT NOT NULL,
  PRIMARY KEY (habit_id, day)
);
CREATE INDEX completion_by_day ON completion(day, habit_id);
CREATE TABLE day_result (
  day TEXT PRIMARY KEY NOT NULL,
  card_id TEXT,
  roll INTEGER CHECK (typeof(roll) = 'integer' AND roll BETWEEN 1 AND 6 OR roll IS NULL),
  CHECK (card_id IS NOT NULL OR roll IS NOT NULL)
);
CREATE TABLE source (
  id TEXT PRIMARY KEY NOT NULL,
  name TEXT NOT NULL,
  feed_url TEXT NOT NULL UNIQUE,
  last_attempt_at TEXT,
  last_success_at TEXT,
  error_code TEXT CHECK (error_code IN ('timeout','http','parse','network'))
);
CREATE TABLE article (
  id INTEGER PRIMARY KEY,
  canonical_url TEXT NOT NULL UNIQUE,
  url TEXT NOT NULL,
  title TEXT NOT NULL CHECK (length(trim(title)) > 0),
  description TEXT,
  published_at TEXT,
  source_id TEXT NOT NULL REFERENCES source(id)
);
CREATE TABLE source_item (
  source_id TEXT NOT NULL REFERENCES source(id),
  article_id INTEGER NOT NULL REFERENCES article(id),
  PRIMARY KEY (source_id, article_id)
);
CREATE INDEX source_item_by_article ON source_item(article_id);
CREATE TABLE article_state (
  article_id INTEGER PRIMARY KEY REFERENCES article(id),
  rating INTEGER NOT NULL DEFAULT 0 CHECK (rating IN (-1,0,1)),
  opened INTEGER NOT NULL DEFAULT 0 CHECK (opened IN (0,1)),
  favorite INTEGER NOT NULL DEFAULT 0 CHECK (favorite IN (0,1)),
  favorite_active INTEGER NOT NULL DEFAULT 0 CHECK (favorite_active IN (0,1)),
  hidden INTEGER NOT NULL DEFAULT 0 CHECK (hidden IN (0,1)),
  CHECK (favorite_active <= favorite)
);
CREATE TABLE embedding (
  model TEXT NOT NULL,
  revision TEXT NOT NULL,
  text_hash TEXT NOT NULL,
  dimensions INTEGER NOT NULL CHECK (dimensions > 0),
  vector BLOB NOT NULL CHECK (typeof(vector) = 'blob' AND length(vector) = 4 * dimensions),
  PRIMARY KEY (model, revision, text_hash)
);
COMMIT;
