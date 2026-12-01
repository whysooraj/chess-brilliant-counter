"""Collect every Chess.com game id ever used in any committed validation dataset
(all git revisions of V1/V2/V3). Older datasets stored the id only inside the
record id, e.g. neg_quiet_001_<gameid>, so both forms are parsed."""
import json, re, subprocess
from pathlib import Path

FILES = ("validation_dataset.json", "validation_dataset_v2.json", "validation_dataset_v3.json")
OUT = Path("validation_suite/previously_used_game_ids.json")


def collect():
    revs = subprocess.run(
        ["git", "log", "--format=%h", "--"] + [f"validation_suite/{f}" for f in FILES],
        capture_output=True, text=True, check=True).stdout.split()
    ids = set()
    for r in revs:
        for f in FILES:
            p = subprocess.run(["git", "show", f"{r}:validation_suite/{f}"], capture_output=True, text=True)
            if p.returncode:
                continue
            for it in json.loads(p.stdout):
                for cand in (str(it.get("source_game_id", "")), (re.search(r"_(\d{8,})$", it["id"]) or [None, ""])[1]):
                    if cand.isdigit():
                        ids.add(cand)
    for f in FILES:  # uncommitted working copies
        p = Path("validation_suite") / f
        if p.exists():
            for it in json.loads(p.read_text()):
                m = re.search(r"_(\d{8,})$", it["id"])
                if m:
                    ids.add(m.group(1))
    OUT.write_text(json.dumps(sorted(ids), indent=1))
    return ids


if __name__ == "__main__":
    print(len(collect()), "game ids ->", OUT)
