"""Remember which jobs were already emailed, in seen.json.

Format: {"<job id>": "<date first emailed>"}
"""
import json
import os

SEEN_FILE = "seen.json"


def load_seen(path=SEEN_FILE):
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def save_seen(seen, path=SEEN_FILE):
    # Write to a temp file first so a crash can't leave a half-written seen.json.
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(seen, f, indent=2, sort_keys=True)
    os.replace(tmp, path)
