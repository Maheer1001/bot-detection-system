import csv
import os
from pathlib import Path
from random import Random
from uuid import uuid4
from collections import defaultdict
import psycopg
from db.get_conn import get_connection_uri


def process_burst(burst, filename, rng):
    slices = []
    burst_length = len(burst)
    start = 0

    while burst_length - start >= 60:
        slice_len = rng.randint(60, 400)
        chunk = burst[start : start + slice_len]
        start += len(chunk)
        slices.append((chunk, filename))

    return slices


# takes a finished block, chops into 50 keystroke chunks, subtracts t_down_ms (offset) from all
# 50 keys to make sure each segment begins at 0 ms to follow our DB schema.
def process_keystroke_block(block):
    segments = []
    start = 0

    while len(block) - start >= 50:
        chunk = block[start : start + 50]
        start += 50
        offset = min(event[1] for event in chunk)
        normalised = [(key, t_down - offset, t_up - offset) for (key, t_down, t_up) in chunk]
        segments.append(normalised)

    return segments


def load_boun_mouse(boun_dir, target_sessions):
    """
    Purpose of this function is to transform a piece of the Boun dataset into our DB schema.
    Uses a set seed so that this exact piece can be reproduced.

    Returns one tuple (user_rows, sessions_rows, mouse_events_rows), which corresponds to the
    tables in schema.sql.

    Takes in two parameters:
      - boun_dir: root directory of the dataset
      - target_sessions: the number of sessions from the dataset we want to extract
    """

    dir_path = Path(boun_dir)

    # grab all file names and map them to labels: "1" = actual user, "0" = impostor.
    # in the boun dataset: "1" corresponded to the actual user's mouse movements. a "0" corresponded to an human impostor using their device.
    with open(dir_path / "labels.csv", "r", newline="") as file:
        rows = list(csv.reader(file))
        labels_map = { row[1]: row[2] for row in rows if len(row) >= 3 } # ("filename": "label") mapping
    
    users = ["user1", "user10", "user11", "user12"]

    # grab all files by user that genuinely correspond to the user, so filtering out all the impostors.
    files_by_user = {}
    for user in users:
        files_by_user[user] = []

        curr_training_path = dir_path / "users" / user / "training"
        curr_internal_tests_path = dir_path / "users" / user / "internal_tests"
        curr_external_tests_path = dir_path / "users" / user / "external_tests"

        if curr_training_path.is_dir():
            for csv_path in sorted(curr_training_path.glob("*.csv")):
                if csv_path.stat().st_size > 0:
                    files_by_user[user].append(csv_path)

        if curr_internal_tests_path.is_dir():
            for csv_path in sorted(curr_internal_tests_path.glob("*.csv")):
                if csv_path.stat().st_size > 0 and labels_map.get(csv_path.name) == "1":
                    files_by_user[user].append(csv_path)

        if curr_external_tests_path.is_dir():
            for csv_path in sorted(curr_external_tests_path.glob("*.csv")):
                if csv_path.stat().st_size > 0 and labels_map.get(csv_path.name) == "1":
                    files_by_user[user].append(csv_path)

    rng = Random(42) # fixed seed to ensure sliced dataset can be reproduced.

    # we need these to resolve the mismatch between how these values are named in the bot data,
    # and how they are named in the boun mouse dataset.
    STATE_MAP = { "Move": "move", "Drag": "drag", "Pressed": "press", "Released": "release" }
    BUTTON_MAP = { "None": "none", "Left": "left", "Right": "right" }       

    target_per_user = target_sessions // len(users)

    # initialise lists to hold table rows
    user_rows = []
    sessions_rows = []
    mouse_event_rows = []

    # below loops through each user's csv files using a DictReader.
    # it calculates burst timings: i.e. if a burst has finished (defined by a 5 second break in mouse inputs)
    # we process this burst and then add it to browsing slices (bot data is 100% browsing so do this to prevent CNN cheating)
    for user, csv_paths in files_by_user.items():
        browsing_slices = []
        other_slices = []

        for csv_path in csv_paths:
            burst = []
            prev_timestamp = None
            prev_window = None

            with open(csv_path, "r", newline="") as file:
                reader = csv.DictReader(file)

                for row in reader:
                    timestamp = float(row["client_timestamp"])
                    window = row["window"]

                    if burst and prev_timestamp and (timestamp - prev_timestamp > 5.0 or window != prev_window):
                        new_slices = process_burst(burst, csv_path.name, rng)
                        if prev_window == "browsing":
                            browsing_slices.extend(new_slices)
                        else:
                            other_slices.extend(new_slices)

                        burst = []

                    burst.append((timestamp, float(row["x"]), float(row["y"]), BUTTON_MAP.get(row["button"], "none"), STATE_MAP[row["state"]], window))
                    prev_timestamp = timestamp
                    prev_window = window

                if burst:
                    new_slices = process_burst(burst, csv_path.name, rng)
                    if prev_window == "browsing":
                        browsing_slices.extend(new_slices)
                    else:
                        other_slices.extend(new_slices)

                    burst = []

            if len(browsing_slices) >= target_per_user * 3: break

        # boun dataset has no demographic data so just put in what is relevant for each user
        user_rows.append((
            f"boun_{user}",
            "boun",
            "human",
            None,
            None,
            None,
            None,
            None,
            None,
            None
        ))

        # top up the chosen slices if we have less than our per-user target number of slices
        rng.shuffle(browsing_slices)
        chosen = browsing_slices[:target_per_user]
        if (len(chosen) < target_per_user):
            rng.shuffle(other_slices)
            chosen.extend(other_slices[:target_per_user - len(chosen)])

        # below nested loops turn our chosen slices into a parent Sessions row with many child MouseEvents
        # rows, just like how our bot data is formatted, linked by session_id.

        # loop over chunk and filename in chosen and grab when the chunk begins and ends (timestamp boundaries).
        # store this in sessions_rows with the timestamp boundaries and other relevant data.
        for (chunk, filename) in chosen:
            session_id = f"boun_m_{uuid4().hex}"
            first_timestamp, last_timestamp = chunk[0][0], chunk[-1][0]
            sessions_rows.append((
                session_id, # Sessions(session_id)
                "boun", # Sessions(source)
                "mouse", # Sessions(modality)
                f"boun_{user}", # Sessions(author_id)
                round(first_timestamp * 1000), # Sessions(start_epoch_ms)
                len(chunk), # Sessions(n_events)
                round((last_timestamp - first_timestamp) * 1000), # Sessions(duration_ms)
                filename # Sessions(run_id)
            ))

            # enumerate(chunk) numbers each event in a chunk, e.g. 0 (1570079547.403, 1268.0, 597.0, "none", "move",    "browsing")
            # we store both the session_id and this ordered index so we preserve the MouseEvents PK.
            # and session_id is the FK that links into the Sessions table
            for (event_idx, event) in enumerate(chunk):
                mouse_event_rows.append((
                    session_id,
                    event_idx,
                    round((event[0] - first_timestamp) * 1000), # MouseEvents(t_ms)
                    event[1], # MouseEvents(x_px)
                    event[2], # MouseEvents(y_px)
                    event[3], # MouseEvents(button)
                    event[4], # MouseEvents(action)
                    event[5], # MouseEvents(window_category)
                    True, # MouseEvents(is_trusted)
                    "mouse" # MouseEvents(pointer_type)
                ))

    return (user_rows, sessions_rows, mouse_event_rows)


def load_freetext_keystrokes(keystroke_dynamics_dir, target_sessions):
    dir_path = Path(keystroke_dynamics_dir)

    # read the free-text.csv file, this time can read it directly as all the data is in one file
    with open(dir_path / "free-text.csv", "r", newline="") as file:
        reader = csv.reader(file)
        next(reader)

        block = []
        current_t_down = 0
        segments_by_participant = defaultdict(list)
        previous_participant_session = None
        for row in reader:
            if len(row) < 6:
                continue
            participant = row[0]
            original_session = row[1]
            key1 = row[2]
            key2 = row[3]

            # a few rows out of 500,000+ have " as a keystroke unescaped which is causing issues.
            # used this try except as a quick fix.
            try:
                du1_sec = float(row[4])
            except ValueError:
                if block and previous_participant_session is not None:
                    segments_by_participant[previous_participant_session[0]].extend(process_keystroke_block(block))
                block, current_t_down = [], 0
                continue
            
            dd_raw = row[5]

            participant_session = (participant, original_session)

            # make sure that if the file went to a new participant without an empty key2 row, flush
            # the block into segments_by_participant as this means the block is definitely finished.
            if block and previous_participant_session is not None and participant_session != previous_participant_session:
                segments_by_participant[previous_participant_session[0]].extend(process_keystroke_block(block))
                block, current_t_down = [], 0

            hold_ms = round(du1_sec * 1000)
            block.append((key1, current_t_down, current_t_down + hold_ms))

            if key2 == "" or dd_raw == "" or abs(float(dd_raw)) > 10.0:
                segments_by_participant[participant].extend(process_keystroke_block(block))
                block, current_t_down = [], 0
            else:
                current_t_down += round(float(dd_raw) * 1000)

            previous_participant_session = participant_session

        if block and previous_participant_session is not None:
            segments_by_participant[previous_participant_session[0]].extend(process_keystroke_block(block))

    rng = Random(42) # fixed seed to ensure sliced dataset can be reproduced.
    sessions_by_participant = defaultdict(list)

    # below loop groups every 3 segments per participant, such that each 3 segments is a 150-keystroke session.
    for participant, segments in segments_by_participant.items():
        i = 0
        while len(segments) - i >= 3:
            three_segments = segments[i : i + 3]
            i += 3
            sessions_by_participant[participant].append(three_segments)
        rng.shuffle(sessions_by_participant[participant])

    chosen = []
    participants = sorted(sessions_by_participant.keys())
    round_index = 0

    # below loop round-robin selects one session from each participant.
    # this happens until chosen hits target_sessions (target_sessions = 1000 to match bot data sessions no.)
    while len(chosen) < target_sessions:
        added_any = False
        for p in participants:
            if round_index < len(sessions_by_participant[p]):
                chosen.append((p, sessions_by_participant[p][round_index]))
                added_any = True
                if len(chosen) == target_sessions:
                    break

        if not added_any:
            break
        round_index += 1

    user_rows, sessions_rows, segments_rows, keystrokes_rows = [], [], [], []
    seen_users = set()

    # CURSED: TRIPLE NESTED FOR LOOPS! who cares right, its only gonna run once...?
    # below loop transforms the data into rows that match our DB schema from schema.sql.
    for (participant, three_segments) in chosen:
        if participant not in seen_users:
            seen_users.add(participant)
            user_rows.append((
                f"kd_{participant}",
                "keystroke_dynamics",
                "human",
                None,
                None,
                None,
                None,
                None,
                None,
                None
            ))

        session_id = f"kd_k_{uuid4().hex}"
        total_keys = sum(len(segment) for segment in three_segments)
        total_duration_ms = sum(max(event[2] for event in segment) for segment in three_segments)

        sessions_rows.append((
            session_id,
            "keystroke_dynamics",
            "keystroke",
            f"kd_{participant}",
            None,
            total_keys,
            total_duration_ms,
            f"{participant}_freetext"
        ))

        for (segment_number, segment) in enumerate(three_segments, start=1):
            segments_rows.append((
                "keystroke_dynamics",
                session_id,
                segment_number,
                0,
                "free_text",
                None,
                len(segment),
                None
            ))

            for (sequence, (key, t_down_ms, t_up_ms)) in enumerate(segment):
                keystrokes_rows.append((
                    session_id,
                    segment_number,
                    sequence,
                    key,
                    t_down_ms,
                    t_up_ms,
                    False,
                    True
                ))

    return (user_rows, sessions_rows, segments_rows, keystrokes_rows)


def copy_into_postgres(conn, table, columns, rows, conflict_cols):
    if not rows:
        return

    columns_csv = ", ".join(columns)
    conflict_csv = ", ".join(conflict_cols)
    staging_table = f"tmp_{table}"

    with conn.cursor() as cursor:
        # below cursor.execute() creates temporary staging table.
        # need this because copying from STDIN directly in Postgres doesn't work when handling ON CONFLICT.
        cursor.execute(f"CREATE TEMP TABLE {staging_table} (LIKE {table} INCLUDING DEFAULTS) ON COMMIT DROP;")

        # copy to the temporary table
        with cursor.copy(f"COPY {staging_table} ({columns_csv}) FROM STDIN") as copy:
            for row in rows:
                copy.write_row(row)

        # insert into the DB from the temporary table and handle conflicts with DO NOTHING.
        cursor.execute(
            f"INSERT INTO {table} ({columns_csv}) SELECT {columns_csv} FROM {staging_table} "
            f"ON CONFLICT ({conflict_csv}) DO NOTHING;"
        )

    # temp table cleans up on commit.
    conn.commit()


if __name__ == "__main__":
    BOUN_DIR = os.environ["BOUN_DIR"]
    KEYSTROKE_DYNAMICS_DIR = os.environ["KEYSTROKE_DYNAMICS_DIR"]

    boun_users, boun_sessions, boun_mouse_events = load_boun_mouse(BOUN_DIR, 1000)
    keystroke_users, keystroke_sessions, keystroke_segments, keystrokes = load_freetext_keystrokes(KEYSTROKE_DYNAMICS_DIR, 1000)

    print(
        f"loaded boun: {len(boun_sessions)} sessions, {len(boun_mouse_events)} mouse events | "
        f"keystrokes: {len(keystroke_sessions)} sessions, {len(keystroke_segments)} segments, {len(keystrokes)} keys"
    )

    with psycopg.connect(get_connection_uri()) as conn:
        copy_into_postgres(
            conn,
            "users",
            ["user_id", "source", "author_type", "bot_category", "bot_name", "bot_model", "handedness", "age_years", "gender", "nationality"],
            boun_users + keystroke_users,
            ["user_id"],
        )
        copy_into_postgres(
            conn,
            "sessions",
            ["session_id", "source", "modality", "author_id", "start_epoch_ms", "n_events", "duration_ms", "run_id"],
            boun_sessions + keystroke_sessions,
            ["session_id"],
        )
        copy_into_postgres(
            conn,
            "segments",
            ["source", "session_id", "segment_no", "segment_start_ms", "task", "prompt", "n_keystrokes", "text_length"],
            keystroke_segments,
            ["session_id", "segment_no"],
        )
        copy_into_postgres(
            conn,
            "mouseevents",
            ["session_id", "event_idx", "t_ms", "x_px", "y_px", "button", "action", "window_category", "is_trusted", "pointer_type"],
            boun_mouse_events,
            ["session_id", "event_idx"],
        )
        copy_into_postgres(
            conn,
            "keystrokes",
            ["session_id", "segment_no", "seq", "key", "t_down_ms", "t_up_ms", "is_repeat", "is_trusted"],
            keystrokes,
            ["session_id", "segment_no", "seq"],
        )

    print("Merge complete!")
    

