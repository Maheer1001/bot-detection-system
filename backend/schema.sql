CREATE TABLE IF NOT EXISTS Users (
    user_id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    author_type TEXT NOT NULL CHECK (author_type = 'human' OR author_type = 'bot'),
    bot_category TEXT ,
    bot_name TEXT,
    bot_model TEXT,
    handedness TEXT,
    age_years INTEGER,
    gender TEXT,
    nationality TEXT
);


CREATE TABLE IF NOT EXISTS Sessions (
    session_id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    modality TEXT CHECK (modality = 'keystroke' OR modality = 'mouse'),
    author_id TEXT NOT NULL,
    split_origin TEXT,
    start_epoch_ms BIGINT,
    n_events INTEGER,
    duration_ms BIGINT,
    capture_id TEXT,
    os TEXT,
    pointing_device TEXT,
    browser_name TEXT,
    browser_version TEXT,
    device_pixel_ratio REAL,
    screen_width_px INTEGER,
    screen_height_px INTEGER,
    automation_method TEXT,
    run_id TEXT,
    FOREIGN KEY (author_id) REFERENCES Users(user_id)
);


CREATE TABLE IF NOT EXISTS Segments (
    source TEXT,
    session_id TEXT,
    segment_no INTEGER,
    segment_start_ms BIGINT,
    task TEXT,
    prompt TEXT,
    n_keystrokes INTEGER,
    text_length INTEGER,
    PRIMARY KEY (session_id, segment_no),
    FOREIGN KEY (session_id) REFERENCES Sessions(session_id)
);


CREATE TABLE IF NOT EXISTS MouseEvents (
    session_id TEXT,
    event_idx INTEGER,
    t_ms BIGINT,
    x_px DOUBLE PRECISION,
    y_px DOUBLE PRECISION,
    button TEXT,
    action TEXT,
    window_category TEXT,
    is_trusted BOOLEAN,
    pointer_type TEXT,
    PRIMARY KEY (session_id, event_idx),
    FOREIGN KEY (session_id) REFERENCES Sessions(session_id)
);


CREATE TABLE IF NOT EXISTS Keystrokes (
    session_id TEXT,
    segment_no INTEGER,
    seq INTEGER,
    key TEXT,
    t_down_ms BIGINT,
    t_up_ms BIGINT,
    is_repeat BOOLEAN,
    is_trusted BOOLEAN,
    PRIMARY KEY (session_id, segment_no, seq),
    FOREIGN KEY (session_id, segment_no) REFERENCES Segments(session_id, segment_no)
);


-- tables for use with Guard

CREATE TABLE IF NOT EXISTS KvStore (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    expires_at BIGINT NOT NULL
);


CREATE TABLE IF NOT EXISTS RootSessionID (
    root_session_id TEXT PRIMARY KEY,
    user_id TEXT,
    is_trusted BOOLEAN NOT NULL DEFAULT FALSE,
    capture_id TEXT UNIQUE,
    trust_score REAL,
    assigned_tier TEXT,
    ws_seen_at BIGINT,
    created_at BIGINT
);


CREATE TABLE IF NOT EXISTS SessionIDRelation (
    child_session_id TEXT PRIMARY KEY,
    root_session_id TEXT NOT NULL,
    is_temp BOOLEAN NOT NULL DEFAULT TRUE,
    FOREIGN KEY (root_session_id) REFERENCES RootSessionID(root_session_id)
);


-- changes since Azure Flexible went live

ALTER TABLE RootSessionID
    ADD COLUMN IF NOT EXISTS capture_id TEXT UNIQUE,
    ADD COLUMN IF NOT EXISTS trust_score REAL,
    ADD COLUMN IF NOT EXISTS assigned_tier TEXT,
    ADD COLUMN IF NOT EXISTS ws_seen_at BIGINT,
    ADD COLUMN IF NOT EXISTS created_at BIGINT;
