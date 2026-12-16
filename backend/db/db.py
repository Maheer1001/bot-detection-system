from .get_conn import get_connection_uri
import psycopg
import psycopg_pool
from uuid import uuid4
import time

conn_string = get_connection_uri()

pool = psycopg_pool.ConnectionPool(conn_string)


def upsert_user(user_data):
    values = (
        user_data.get("user_id", "own_u001"),
        user_data.get("source", "own"),
        user_data.get("author_type", "human"),
        user_data.get("bot_category"),
        user_data.get("bot_name"),
        user_data.get("bot_model"),
        user_data.get("handedness"),
        user_data.get("age_years"),
        user_data.get("gender"),
        user_data.get("nationality")
    )

    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO users (user_id, source, author_type, bot_category, bot_name, bot_model, handedness, age_years, gender, nationality)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (user_id) DO UPDATE SET
                    author_type = EXCLUDED.author_type,
                    bot_category = COALESCE(EXCLUDED.bot_category, users.bot_category),
                    bot_name = COALESCE(EXCLUDED.bot_name, users.bot_name),
                    bot_model = COALESCE(EXCLUDED.bot_model, users.bot_model),
                    handedness = COALESCE(EXCLUDED.handedness, users.handedness),
                    age_years = COALESCE(EXCLUDED.age_years, users.age_years),
                    gender = COALESCE(EXCLUDED.gender, users.gender),
                    nationality = COALESCE(EXCLUDED.nationality, users.nationality);
                """,
                values
            )

        conn.commit()


def create_capture(meta):
    capture_id = str(uuid4())
    source = meta.get("source", "own")
    author_id = meta.get("author_id") or meta.get("user_id") or "own_u001"
    author_type = meta.get("author_type", "human")
    start_epoch_ms = meta.get("start_epoch_ms") or int(time.time() * 1000)

    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO users (
                    user_id, source, author_type, bot_category, bot_name,
                    bot_model, handedness, age_years, gender, nationality
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (user_id) DO NOTHING;
                """,
                (
                    author_id,
                    source,
                    author_type,
                    meta.get("bot_category"),
                    meta.get("bot_name"),
                    meta.get("bot_model"),
                    meta.get("handedness"),
                    meta.get("age_years"),
                    meta.get("gender"),
                    meta.get("nationality"),
                ),
            )

            for modality in ("keystroke", "mouse"):
                session_id = str(uuid4())
                values = (
                    session_id,
                    source,
                    modality,
                    author_id,
                    meta.get("split_origin"),
                    start_epoch_ms,
                    capture_id,
                    meta.get("os"),
                    meta.get("pointing_device", "unknown"),
                    meta.get("browser_name"),
                    meta.get("browser_version"),
                    meta.get("device_pixel_ratio"),
                    meta.get("screen_width_px"),
                    meta.get("screen_height_px"),
                    meta.get("automation_method"),
                    meta.get("run_id"),
                )

                cursor.execute(
                    """
                    INSERT INTO sessions (
                        session_id, source, modality, author_id, split_origin,
                        start_epoch_ms, n_events, duration_ms, capture_id,
                        os, pointing_device, browser_name, browser_version,
                        device_pixel_ratio, screen_width_px, screen_height_px,
                        automation_method, run_id
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, 0, 0, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                    """,
                    values,
                )

        conn.commit()

    return capture_id


def get_capture_sessions(capture_id):
    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT session_id, modality, start_epoch_ms FROM sessions WHERE capture_id = %s;", (capture_id,))

            rows = cursor.fetchall()
            data = {}
            for session_id, modality, start_epoch_ms in rows:
                data[modality] = (session_id, start_epoch_ms)

        conn.commit()

    return data or None


def ingest_event(capture_id, event_type, data):
    sessions = get_capture_sessions(capture_id)
    if not sessions:
        raise ValueError("Capture not found")

    if event_type in ("keystroke", "segment"):
        keystroke_session_id, _ = sessions["keystroke"]
        events = data.get("events") if "events" in data else ([] if event_type == "segment" else [data])
        segment_no = data.get("segment_no", 1)

        with pool.connection() as conn:
            with conn.cursor() as cursor:
                values = (
                    data.get("source", "own"),
                    keystroke_session_id,
                    segment_no,
                    data.get("segment_start_ms") or (events[0].get("t_down_ms", 0) if events else 0),
                    data.get("task"),
                    data.get("prompt"),
                    len(events),
                    data.get("text_length")
                )

                cursor.execute(
                    """
                    INSERT INTO segments (
                        source, session_id, segment_no, segment_start_ms,
                        task, prompt, n_keystrokes, text_length
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (session_id, segment_no) DO UPDATE SET
                        n_keystrokes = segments.n_keystrokes + EXCLUDED.n_keystrokes,
                        text_length = COALESCE(EXCLUDED.text_length, segments.text_length);
                    """,
                    values
                )

                for event in events:
                    values = (
                        keystroke_session_id,
                        segment_no,
                        event.get("seq"),
                        event.get("key"),
                        event.get("t_down_ms"),
                        event.get("t_up_ms"),
                        event.get("is_repeat", False),
                        event.get("is_trusted", True)
                    )

                    cursor.execute(
                        """ 
                        INSERT INTO keystrokes (
                            session_id, segment_no, seq, key,
                            t_down_ms, t_up_ms, is_repeat, is_trusted
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (session_id, segment_no, seq) DO NOTHING;
                        """,
                        values
                    )

                values = (
                    len(events),
                    max(((e.get("t_up_ms") or e.get("t_down_ms") or 0) for e in events), default=0),
                    keystroke_session_id
                )

                if events:
                    cursor.execute(
                        """
                        UPDATE sessions
                        SET n_events = n_events + %s,
                            duration_ms = GREATEST(duration_ms, %s)
                        WHERE session_id = %s;
                        """,
                        values
                    )

            conn.commit()

    elif event_type == "mouse":
        mouse_session_id, _ = sessions["mouse"]
        events = data.get("events") if "events" in data else [data]

        with pool.connection() as conn:
            with conn.cursor() as cursor:
                for event in events:
                    values = (
                        mouse_session_id,
                        event.get("event_idx"),
                        event.get("t_ms"),
                        event.get("x_px"),
                        event.get("y_px"),
                        event.get("button"),
                        event.get("action"),
                        event.get("window_category", "viewport"),
                        event.get("is_trusted", True),
                        event.get("pointer_type", "mouse")
                    )

                    cursor.execute(
                        """
                        INSERT INTO mouseevents (
                            session_id, event_idx, t_ms, x_px, y_px,
                            button, action, window_category, is_trusted, pointer_type
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (session_id, event_idx) DO NOTHING;
                        """,
                        values
                    )

                values = (
                    len(events),
                    max(((e.get("t_ms") or 0) for e in events), default=0),
                    mouse_session_id
                )

                if events:
                    cursor.execute(
                        """
                        UPDATE sessions
                        SET n_events = n_events + %s,
                            duration_ms = GREATEST(duration_ms, %s)
                        WHERE session_id = %s;
                        """,
                        values
                    )

            conn.commit()


def set_db_value(key, value, expires_at):
    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO kvstore (key, value, expires_at)
                VALUES (%s, %s, %s)
                ON CONFLICT (key) DO UPDATE 
                    SET value = EXCLUDED.value,
                        expires_at = EXCLUDED.expires_at;
                """,
                (key, value, expires_at)
            )

        conn.commit()


def get_db_value(key, delete_now):
    with pool.connection() as conn:
        with conn.cursor() as cursor:
            if not delete_now:
                cursor.execute(
                    """
                    SELECT value, expires_at
                    FROM kvstore
                    WHERE key = %s;
                    """,
                    (key,)
                )

                rows = cursor.fetchall() # [0][1] will be expires_at
                current_epoch_ms = int(time.time() * 1000)

                if not rows:
                    return None

                if rows[0][1] <= current_epoch_ms:
                    cursor.execute(
                        """
                        DELETE FROM kvstore
                        WHERE key = %s;
                        """,
                        (key,)
                    )
                    return None

                return rows[0][0]
            else:
                cursor.execute(
                    """
                    SELECT value, expires_at
                    FROM kvstore
                    WHERE key = %s
                    """,
                    (key,)
                )

                rows = cursor.fetchall()
                current_epoch_ms = int(time.time() * 1000)

                if not rows:
                    return None

                if rows[0][1] <= current_epoch_ms:
                    cursor.execute(
                        """
                        DELETE FROM kvstore
                        WHERE key = %s;
                        """,
                        (key,)
                    )
                    return None                

                cursor.execute(
                    """
                    DELETE FROM kvstore
                    WHERE key = %s
                    """,
                    (key,)
                )

                return rows[0][0]

        conn.commit()


def get_child_session_id_valid(guard_session_id):
    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT rootsessionid.is_trusted, sessionidrelation.is_temp
                FROM rootsessionid
                INNER JOIN sessionidrelation ON 
                    sessionidrelation.root_session_id = rootsessionid.root_session_id
                WHERE child_session_id = %s
                """,
                (guard_session_id,)
            )

            rows = cursor.fetchall()

            if not rows:
                return (False, False)

            is_trusted = rows[0][0]
            is_temp = rows[0][1]

        conn.commit()

    return (is_trusted, is_temp)
    

def get_root_session_id_valid(captcha_session_id):
    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT is_trusted
                FROM rootsessionid
                WHERE root_session_id = %s;
                """,
                (captcha_session_id,)
            )

            rows = cursor.fetchall()

            if not rows:
                return False

            is_trusted = rows[0][0]

        conn.commit()

    return is_trusted


def link_and_verify_session_id(captcha_session_id, guard_session_id):
    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT is_trusted
                FROM rootsessionid
                WHERE root_session_id = %s;
                """,
                (captcha_session_id,)
            )

            rows = cursor.fetchall()

            if not rows:
                return False

            is_trusted = rows[0][0]

            cursor.execute(
                """
                INSERT INTO sessionidrelation
                    (child_session_id, root_session_id)
                VALUES (%s, %s)
                ON CONFLICT (child_session_id) DO UPDATE
                    SET root_session_id = EXCLUDED.root_session_id,
                        is_temp = EXCLUDED.is_temp;
                """,
                (
                    guard_session_id,
                    captcha_session_id
                )
            )  

        conn.commit()

    return is_trusted


def update_temporal_session_id(temporary_guard_session_id, new_guard_session_id):
    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                UPDATE sessionidrelation SET
                    child_session_id = %s,
                    is_temp = FALSE
                WHERE child_session_id = %s AND is_temp = TRUE;
                """,
                (new_guard_session_id, temporary_guard_session_id)
            )

        conn.commit()
        

def get_capture_events(capture_id):
    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT session_id, modality FROM sessions WHERE capture_id = %s;", (capture_id,))
            rows = cursor.fetchall()
            if not rows:
                return None

            mouse_session_ids = [ session_id for session_id, modality in rows if modality == "mouse" ]
            keystroke_session_ids = [ session_id for session_id, modality in rows if modality == "keystroke" ]

            mouse_events = []
            if mouse_session_ids:
                cursor.execute(
                    """
                    SELECT t_ms, x_px, y_px, action
                    FROM mouseevents
                    WHERE session_id = ANY(%s)
                    ORDER BY event_idx;
                    """,
                    (mouse_session_ids,)
                )
                mouse_events = [
                    { "t_ms": t_ms, "x_px": x_px, "y_px": y_px, "action": action }
                    for t_ms, x_px, y_px, action in cursor.fetchall()
                ]

            key_segments = []
            if keystroke_session_ids:
                cursor.execute(
                    """
                    SELECT segment_no, key, t_down_ms, t_up_ms
                    FROM keystrokes
                    WHERE session_id = ANY(%s)
                    ORDER BY segment_no, seq;
                    """,
                    (keystroke_session_ids,)
                )
                by_segment = {}

                for segment_no, key, t_down_ms, t_up_ms in cursor.fetchall():
                    by_segment.setdefault(segment_no, []).append(
                        { "key": key, "t_down_ms": t_down_ms, "t_up_ms": t_up_ms }
                    )
                key_segments = list(by_segment.values())

        conn.commit()

    return (mouse_events, key_segments)


def update_root_trust(capture_id, trust_score, assigned_tier, is_trusted):
    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                UPDATE rootsessionid
                SET trust_score = %s,
                    assigned_tier = %s,
                    is_trusted = %s
                WHERE capture_id = %s;
                """,
                (
                    trust_score,
                    assigned_tier,
                    is_trusted,
                    capture_id
                )
            )

        conn.commit()


def link_capture_to_guard_session(capture_id, guard_session_id):
    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                UPDATE rootsessionid
                SET capture_id = %s,
                    ws_seen_at = %s
                WHERE root_session_id = (
                    SELECT root_session_id
                    FROM sessionidrelation
                    WHERE child_session_id = %s
                )
                  AND capture_id IS NULL;
                """,
                (capture_id, int(time.time() * 1000), guard_session_id)
            )

        conn.commit()


def get_tier_for_guard_session(guard_session_id):
    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT r.assigned_tier
                FROM sessionidrelation s
                JOIN rootsessionid r ON r.root_session_id = s.root_session_id
                WHERE s.child_session_id = %s;
                """,
                (guard_session_id,)
            )
            row = cursor.fetchone()

        conn.commit()

    if not row or row[0] not in ("easy", "medium", "hard"):
        return None

    return row[0]


def get_capture_for_guard_session(guard_session_id):
    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT r.capture_id
                FROM sessionidrelation s
                JOIN rootsessionid r ON r.root_session_id = s.root_session_id
                WHERE s.child_session_id = %s;
                """,
                (guard_session_id,)
            )
            row = cursor.fetchone()

        conn.commit()

    return row[0] if row else None


def create_root_session(captcha_session_id):
    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO rootsessionid (root_session_id, created_at)
                VALUES (%s, %s)
                ON CONFLICT (root_session_id) DO NOTHING;
                """,
                (captcha_session_id, int(time.time() * 1000))
            )

        conn.commit()


def get_guard_session_trust(guard_session_id):
    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT r.is_trusted, r.trust_score
                FROM sessionidrelation s
                JOIN rootsessionid r ON r.root_session_id = s.root_session_id
                WHERE s.child_session_id = %s;
                """,
                (guard_session_id,)
            )
            row = cursor.fetchone()

        conn.commit()

    if not row or row[1] is None:
        return None

    return row[0]


def grant_unscored_trust(guard_session_id):
    with pool.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                UPDATE rootsessionid
                SET is_trusted = TRUE
                WHERE root_session_id = (
                    SELECT root_session_id
                    FROM sessionidrelation
                    WHERE child_session_id = %s
                )
                  AND trust_score IS NULL
                  AND capture_id IS NOT NULL;
                """,
                (guard_session_id,)
            )

        conn.commit()
