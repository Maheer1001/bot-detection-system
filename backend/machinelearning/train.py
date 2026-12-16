from collections import defaultdict
import torch.nn as nn
import torch
from random import Random
import numpy as np
from torch.utils.data import DataLoader, TensorDataset
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support, roc_auc_score
import psycopg
import json
from db.get_conn import get_connection_uri
from pathlib import Path


def load_mouse_sessions(conn):
    with conn.cursor() as cursor:

        # join Sessions with Users
        # purpose of this is to make sure every mouse session_id gets a target label of 1.0 for human, 0.0 for bot.
        # (as user table lists whether a user is bot or human)
        cursor.execute(
            """
            SELECT s.session_id, u.author_type, COALESCE(s.capture_id, s.run_id, s.session_id) AS grp
            FROM sessions s JOIN users u ON u.user_id = s.author_id
            WHERE s.modality = 'mouse' AND s.source <> 'live';
            """
        )
        session_info = { session_id: (1.0 if author_type == "human" else 0.0, group_id) for session_id, author_type, group_id in cursor.fetchall() }

        # takes all mouse events sorted by event_idx (so they're chronological).
        # buckets this all into events_by_session[session_id].
        # stay chronological since 1D CNN needs to scan neighbouring events.
        cursor.execute(
            """
            SELECT session_id, t_ms, x_px, y_px, action
            FROM mouseevents
            ORDER BY session_id, event_idx;
            """
        )
        events_by_session = defaultdict(list)
        for session_id, t_ms, x_px, y_px, action in cursor.fetchall():
            if session_id in session_info:
                events_by_session[session_id].append({ "t_ms": t_ms, "x_px": x_px, "y_px": y_px, "action": action })

        # returns (session_id, label, group_id, event_dicts)
        return [ (session_id, session_info[session_id][0], session_info[session_id][1], events) for session_id, events in events_by_session.items() ]


def load_keystroke_sessions(conn):
    with conn.cursor() as cursor:

        # join Sessions with Users (same reason as before)
        cursor.execute(
            """
            SELECT s.session_id, u.author_type,
                CASE WHEN u.author_type = 'human' THEN s.author_id ELSE COALESCE(s.capture_id, s.session_id) END AS grp
            FROM sessions s JOIN users u ON u.user_id = s.author_id
            WHERE s.modality = 'keystroke' AND s.source <> 'live';
            """
        )
        # maps session_id to (1.0 if human || 0.0 if bot, group_id)
        # group_id is something we have invented to group related sessions together in slices, all for the
        # purpose of training the CNN.
        session_info = { session_id: (1.0 if author_type == "human" else 0.0, group_id) for session_id, author_type, group_id in cursor.fetchall() }

        # grab all of the keystroke data ordered by session_id, segment_no, and seq to keep chronological
        cursor.execute(
            """
            SELECT session_id, segment_no, key, t_down_ms, t_up_ms
            FROM keystrokes
            ORDER BY session_id, segment_no, seq;
            """
        )

        # because t_down_ms goes back to 0 at the beginning of each segment_no in our bot data, we use
        # a 2D dictionary. If we flattened it, boundary between seg 1 and seg 2 would look like a massive -ve jump
        # to a CNN.
        segments_by_session = defaultdict(lambda: defaultdict(list))
        for (session_id, segment_number, key, t_down_ms, t_up_ms) in cursor.fetchall():
            if session_id in session_info:
                segments_by_session[session_id][segment_number].append({ "key": key, "t_down_ms": t_down_ms, "t_up_ms": t_up_ms })

        return [(session_id, session_info[session_id][0], session_info[session_id][1], list(segments.values())) for session_id, segments in segments_by_session.items()]
    

def split_sessions(sessions, seed=42):
    # below separates bots from humans. It then buckets each class by group (each related slice of sessions)
    # from this we can guarantee that training, validation, and test data get 50/50 human vs. bot balance.
    rng = Random(seed)
    by_label_group = { 0.0: defaultdict(list), 1.0: defaultdict(list) }
    for session in sessions:
        by_label_group[session[1]][session[2]].append(session)

    # below shuffles group_ids... assigns 70:15:15 split to train, validation, and testing data.
    train, validation, test = [], [], []
    for (label, sessions_by_group) in by_label_group.items():
        groups = list(sessions_by_group.keys())
        rng.shuffle(groups)
        group_count = len(groups)
        train_count, validation_count = int(0.70 * group_count), int(0.15 * group_count)

        for group in groups[:train_count]: train.extend(sessions_by_group[group])
        for group in groups[train_count : train_count + validation_count]: validation.extend(sessions_by_group[group])
        for group in groups[train_count + validation_count :]: test.extend(sessions_by_group[group])

    return (train, validation, test)


def slice_windows(features, window_size, stride):

    # below: if we have less events than window_size in one session, pads remaining slots
    # on right with 0.0 to keep each window same length (neural networks use rectangular matrices).
    channels, length = features.shape
    windows, masks = [], []
    if length <= window_size:
        window = np.zeros((channels, window_size), dtype=np.float32)
        mask = np.zeros((window_size,), dtype=np.float32)
        window[:, :length] = features
        mask[:length] = 1.0
        return window[None, ...], mask[None, ...]

    # below is the sliding window...
    # slide across sequence by stride, cuts window_size chunks, stacks into 
    for start in range(0, length, stride):
        chunk = features[:, start : start + window_size]
        chunk_length = chunk.shape[1]
        if chunk_length < 16 and windows:
            break

        window = np.zeros((channels, window_size), dtype=np.float32)
        mask = np.zeros((window_size,), dtype=np.float32)

        window[:, :chunk_length] = chunk
        mask[:chunk_length] = 1.0

        windows.append(window)
        masks.append(mask)

        if start + window_size >= length:
            break

    # windows is our rectangular matrix, PyTorch will run some maths on values in it
    # at the same time. this will go through input node, synapses, all hidden layers etc MACHINE LEARNING STUFF!!!
    # masks will be used to tell PyTorch which time steps are real events, and which are fake 0.0 padding.
    return (np.stack(windows), np.stack(masks))


def encode_mouse_events(rows, window_size=128, stride=64):

    # below extracts timestamps and mouse coordinates as float32 arrays (PyTorch uses this by default).
    # this also skips traces with less than 16 events (too little to reliably distinguish anything).
    if len(rows) < 16:
        return np.empty((0, 6, window_size), np.float32), np.empty((0, window_size), np.float32)
    t = np.array([row["t_ms"] for row in rows], dtype=np.float32)
    x = np.array([row["x_px"] for row in rows], dtype=np.float32)
    y = np.array([row["y_px"] for row in rows], dtype=np.float32)

    # below converts coordinates and timestamps to deltas.
    # in boun dataset some had multi-monitor setups which gave negative values.
    # doing this ensures normalisation so the CNN can learn the way mice move rather than monitor layouts.
    dt = np.clip(np.diff(t, prepend=t[0]), 0.0, 5000.0)
    dx = np.clip(np.diff(x, prepend=x[0]), -500.0, 500.0)
    dy = np.clip(np.diff(y, prepend=y[0]), -500.0, 500.0)
    speed = np.hypot(dx, dy) / np.maximum(dt, 1.0)

    # below is to encode press and release mouse click as 0 and 1.
    # also -> takes time delta and squishes it with log1p so the model isn't blinded by large time jumps.
    is_drag = np.array([1.0 if row["action"] == "drag" else 0.0 for row in rows], dtype=np.float32)
    is_click = np.array([1.0 if row["action"] in ("press", "release") else 0.0 for row in rows], dtype=np.float32)
    features = np.stack([np.log1p(dt), dx, dy, speed, is_drag, is_click], axis=0)

    return slice_windows(features, window_size, stride)


def key_to_class(key):
    # changes raw keys into classes: 0 for alphabetic, 1 for numeric, 2 and 3 for utility keys
    # done this so the CNN does not try to memorise specific words and only pays attention to coarser signals.
    if not key:
        return 4
    if len(key) == 1 and key.isalpha():
        return 0
    if len(key) == 1 and key.isdigit():
        return 1
    if key in (" ", "Space", "Spacebar"):
        return 2
    if key in ("Backspace", "Delete"):
        return 3
    return 4


def signed_log1p(values):
    return np.sign(values) * np.log1p(np.abs(values))


def encode_keystroke_events(segments, window_size=64, stride=32):

    all_windows, all_masks = [], []
    for segment in segments:
        if len(segment) < 12:
            continue

        # calculating the core biometrics of keystrokes
        # hold: how long keys are held, down_down: how long between pressing one key and the next key (cadence, can be negative if next key pressed before releasing other)
        # up_down: how long fingers are in the air between pressing two keys, up_up: how long between releasing one key and the next key
        t_down = np.array([row["t_down_ms"] for row in segment], dtype=np.float32)
        t_up = np.array([row["t_up_ms"] for row in segment], dtype=np.float32)
        hold = np.clip(t_up - t_down, 0.0, 2000.0)
        down_down = np.clip(np.diff(t_down, prepend=t_down[0]), -500.0, 5000.0)
        up_down = np.clip(t_down - np.roll(t_up, 1), -500.0, 5000.0)
        up_down[0] = 0.0
        up_up = np.clip(np.diff(t_up, prepend=t_up[0]), -500.0, 5000.0)

        # creates the matrix for PyTorch to apply weights
        # uses a signed log1p helper function to keep sign on negative rollover (when someone presses a key before releasing the last)
        classes = np.zeros((5, len(segment)), dtype=np.float32)
        for (i, row) in enumerate(segment):
            classes[key_to_class(row["key"]), i] = 1.0

        features = np.vstack([np.log1p(hold), signed_log1p(down_down), signed_log1p(up_down), signed_log1p(up_up), classes])
        windows, masks = slice_windows(features, window_size, stride)

        all_windows.append(windows)
        all_masks.append(masks)
        
    if not all_windows:
        return (np.empty((0, 9, window_size), np.float32), np.empty((0, window_size), np.float32))

    return (np.concatenate(all_windows, axis=0), np.concatenate(all_masks, axis=0))


def fit_scaler(X, mask, continuous_channels):

    # uses mask to determine which values are real and which are zero-padding in the matrix.
    # then computes mean and std of each channel, only using the real values.
    valid = mask.astype(bool)
    means, stds = [], []

    for channel in continuous_channels:
        values = X[:, channel, :][valid]
        means.append(float(values.mean()))
        stds.append(float(max(values.std(), 1e-6)))

    return (means, stds)


def apply_scaler(X, mask, means, stds, continuous_channels):

    # scales back values to 0 when they are fake padding
    X = X.copy()

    for (i, channel) in enumerate(continuous_channels):
        X[:, channel, :] = (X[:, channel, :] - means[i]) / stds[i]

    return X * mask[:, None, :]


class BotDetector1DCNN(nn.Module):
    def __init__(self, in_channels, hidden=64, dropout=0.25):
        super().__init__()

        # 3 1-dimensional convolutional layers
        self.conv = nn.Sequential(
            nn.Conv1d(in_channels, hidden, kernel_size=5, padding=2),
            nn.BatchNorm1d(hidden), nn.ReLU(), nn.Dropout(dropout),
            nn.Conv1d(hidden, hidden * 2, kernel_size=5, padding=2),
            nn.BatchNorm1d(hidden * 2), nn.ReLU(), nn.Dropout(dropout),
            nn.Conv1d(hidden * 2, hidden * 2, kernel_size=3, padding=1),
            nn.BatchNorm1d(hidden * 2), nn.ReLU()
        )

        # 2 linear layers to combine conv1d detections to output
        self.head = nn.Sequential(
            nn.Linear(hidden * 4, 64), nn.ReLU(), nn.Dropout(dropout), nn.Linear(64, 1)
        )

    def forward(self, x, mask):

        # x: our batch of windows/slices (the tensor).
        # runs the matrix through self.conv 
        features = self.conv(x)
        expanded_mask = mask.unsqueeze(1)
        avg_pool = (features * expanded_mask).sum(dim=2) / expanded_mask.sum(dim=2).clamp(min=1.0)
        max_pool = features.masked_fill(expanded_mask == 0, -1e9).max(dim=2).values

        return self.head(torch.cat([avg_pool, max_pool], dim=1)).squeeze(-1)


def train_one_model(X_train, mask_train, y_train, X_validation, mask_validation, y_validation, in_channels, epochs=35):
    model = BotDetector1DCNN(in_channels)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-2)
    loss_fn = nn.BCEWithLogitsLoss()
    loader = DataLoader(
        TensorDataset(torch.from_numpy(X_train), torch.from_numpy(mask_train), torch.from_numpy(y_train)),
        batch_size=64, shuffle=True
    )

    best_loss, best_state, patience = float("inf"), None, 0
    X_validation_tensor, mask_validation_tensor, y_validation_tensor = \
        torch.from_numpy(X_validation), \
        torch.from_numpy(mask_validation), \
        torch.from_numpy(y_validation)

    for epoch in range(epochs):
        model.train()
        for (x_batch, mask_batch, y_batch) in loader:
            optimizer.zero_grad()
            loss = loss_fn(model(x_batch, mask_batch), y_batch)
            loss.backward()
            optimizer.step()

        model.eval()
        with torch.no_grad():
            validation_loss = float(loss_fn(model(X_validation_tensor, mask_validation_tensor), y_validation_tensor))
        if validation_loss < best_loss:
            best_loss = validation_loss
            best_state = { name: tensor.clone() for (name, tensor) in model.state_dict().items() }
            patience = 0
        else:
            patience += 1
            if patience >= 6:
                break

    if best_state is not None:
        model.load_state_dict(best_state)

    return model                                    


def evaluate_sessions(name, model, test_sessions, encoder, means, stds, continuous_channels):
    model.eval()
    y_true, y_prob = [], []

    with torch.no_grad():
        for (session_id, label, group, data) in test_sessions:
            windows, masks = encoder(data)
            if len(windows) == 0:
                continue
            windows = apply_scaler(windows, masks, means, stds, continuous_channels)
            mean_logit = float(model(torch.from_numpy(windows), torch.from_numpy(masks)).mean())
            y_true.append(label)
            y_prob.append(float(torch.sigmoid(torch.tensor(mean_logit))))


    y_true, y_prob = np.array(y_true), np.array(y_prob)
    print(f"\n{name} test results (n={len(y_true)})")
    print(f"roc-auc: {roc_auc_score(y_true, y_prob):.4f}")

    for threshold in (0.30, 0.50, 0.75):
        predictions = (y_prob >= threshold).astype(float)
        tn, fp, fn, tp = confusion_matrix(1 - y_true, 1 - predictions).ravel()
        precision, recall, f1, _ = precision_recall_fscore_support(1 - y_true, 1 - predictions, average="binary")
        false_positive_rate = fp / max(fp + tn, 1)
        print(f"tau={threshold:.2f} - bot precision={precision:.3f} - recall={recall:.3f} - f1={f1:.3f} - human fpr={false_positive_rate:.3f}")


def build_arrays(sessions, encoder):
    all_windows, all_masks, all_labels = [], [], []
    for (session_id, label, group, data) in sessions:
        windows, masks = encoder(data)
        if len(windows) == 0:
            continue

        all_windows.append(windows)
        all_masks.append(masks)
        all_labels.append(np.full((len(windows),), label, dtype=np.float32))

    return (np.concatenate(all_windows), np.concatenate(all_masks), np.concatenate(all_labels))


def main():
    artifacts_directory = Path(__file__).resolve().parent / "artifacts"
    artifacts_directory.mkdir(parents=True, exist_ok=True)

    with psycopg.connect(get_connection_uri()) as conn:
        mouse_sessions = load_mouse_sessions(conn)
        keystroke_sessions = load_keystroke_sessions(conn)

    print(f"Loaded {len(mouse_sessions)} mouse sessions and {len(keystroke_sessions)} keystroke sessions")

    configs = [
        ("mouse", mouse_sessions, encode_mouse_events, 6, 128, 64),
        ("keystroke", keystroke_sessions, encode_keystroke_events, 9, 64, 32),
    ]

    scalers = {}
    continuous_channels = [0, 1, 2, 3]

    for name, sessions, encoder, in_channels, window_size, stride in configs:
        train_sessions, validation_sessions, test_sessions = split_sessions(sessions)
        X_train, mask_train, y_train = build_arrays(train_sessions, encoder)
        X_validation, mask_validation, y_validation = build_arrays(validation_sessions, encoder)

        means, stds = fit_scaler(X_train, mask_train, continuous_channels)
        X_train = apply_scaler(X_train, mask_train, means, stds, continuous_channels)
        X_validation = apply_scaler(X_validation, mask_validation, means, stds, continuous_channels)

        model = train_one_model(X_train, mask_train, y_train, X_validation, mask_validation, y_validation, in_channels)
        evaluate_sessions(name, model, test_sessions, encoder, means, stds, continuous_channels)

        torch.save(model.state_dict(), artifacts_directory / f"{name}.pt")
        scalers[name] = {
            "means": means,
            "stds": stds,
            "cont_idx": continuous_channels,
            "window_size": window_size,
            "stride": stride,
            "in_channels": in_channels,
        }

    with open(artifacts_directory / "scalers.json", "w", encoding="utf-8") as file:
        json.dump(scalers, file, indent=2)

    print(f"\nSaved artifacts to {artifacts_directory}")


if __name__ == "__main__":
    main()