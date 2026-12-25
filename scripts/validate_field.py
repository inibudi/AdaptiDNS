"""Offline reconciliation and controlled replay for the six Experiment 3 files."""

from pathlib import Path
import csv, json, hashlib, argparse
from collections import Counter, defaultdict
from statistics import mean
from scripts.replay import replay, stamp
from scripts.controlled import sample
from src.policy import LIMIT


def validate(folder, out):
    hashes = {}

    def read(name):
        file = folder / (name + ".csv")
        hashes[file.name] = hashlib.sha256(file.read_bytes()).hexdigest()
        with file.open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    a, p, b = map(read, ["user_access", "penalty_logs", "bandwidth_logs"])
    targets = {}
    for name, cat in [
        ("gambling", "judi"),
        ("phishing", "penipuan"),
        ("porn", "porno"),
    ]:
        for row in read(name):
            domain = row["domain"].strip().lower().rstrip(".")
            if domain in targets:
                raise ValueError("Duplicate target")
            targets[domain] = cat
    start = stamp("2026-08-15 09:00:00")
    end = stamp("2026-08-15 17:00:00")
    seen = defaultdict(set)
    for r in a:
        if not start <= stamp(r["access_time"]) <= end:
            raise ValueError("Outside experiment window")
        r["domain"] = r["domain"].lower().rstrip(".")
        if r["domain"] in targets:
            seen[r["domain"]].add(r["classification"])
        r["traffic_kind"] = r["status"]
        r["classification_path"] = "rule" if float(r["confidence"]) == 1 else "svm"
    neg = [r for r in a if r["penalty_applied"] == "1"]

    def keys(rows, cols):
        return Counter(tuple(r[c] for c in cols.split()) for r in rows)

    def compare(x, y):
        return {
            "matches": sum((x & y).values()),
            "left_only": sum((x - y).values()),
            "right_only": sum((y - x).values()),
        }

    join1 = compare(
        keys(
            neg, "username access_time classification bandwidth_before bandwidth_after"
        ),
        keys(p, "username applied_at penalty_type bandwidth_before bandwidth_after"),
    )
    join2 = compare(
        keys(p, "username applied_at bandwidth_before bandwidth_after"),
        keys(
            [r for r in b if r["change_type"] == "penalty"],
            "username change_time old_bandwidth new_bandwidth",
        ),
    )
    resets = [r for r in p if r["status"] == "reset"]
    join3 = compare(
        Counter(
            (r["username"], r["reset_at"], r["bandwidth_after"], "10M/10M")
            for r in resets
        ),
        keys(
            [r for r in b if r["change_type"] == "reset"],
            "username change_time old_bandwidth new_bandwidth",
        ),
    )
    durations = [
        (stamp(r["reset_at"]) - stamp(r["applied_at"])).total_seconds() for r in resets
    ]
    episodes = []
    errors = 0
    for user in sorted(set(r["username"] for r in p)):
        rows = sorted(
            (r for r in p if r["username"] == user), key=lambda r: r["applied_at"]
        )
        first = 0
        for i, r in enumerate(rows):
            if r["status"] == "superseded":
                if i + 1 == len(rows) or rows[i + 1]["applied_at"] != r["reset_at"]:
                    errors += 1
                continue
            episodes.append(
                [
                    user,
                    rows[first]["applied_at"],
                    r["applied_at"],
                    r["reset_at"],
                    r["status"],
                    i - first + 1,
                ]
            )
            first = i + 1
    field = dict(
        queries=len(a),
        users=len({r["username"] for r in a}),
        classes=Counter(r["classification"] for r in a),
        origin=Counter(r["status"] for r in a),
        negative_origin=Counter(r["status"] for r in neg),
        events=len(neg),
        penalty_records=len(p),
        bandwidth_changes=len(b),
        access_to_penalty=join1,
        penalty_to_queue=join2,
        reset_to_queue=join3,
        incorrect_limit=sum(
            r["bandwidth_after"]
            != f"{LIMIT[r['penalty_type']]}M/{LIMIT[r['penalty_type']]}M"
            for r in p
        ),
        label_flag_errors=sum(
            (r["classification"] in LIMIT) != (r["penalty_applied"] == "1") for r in a
        ),
        inferred_paths=Counter(r["classification_path"] for r in neg),
        episodes=len(episodes),
        terminal_counts=Counter(r["status"] for r in p),
        broken_links=errors,
        reset_seconds=dict(
            min=min(durations), max=max(durations), mean=round(mean(durations), 3)
        ),
        targets=len(targets),
        visited=len(seen),
        detected=sum(bool(set(LIMIT) & v) for v in seen.values()),
        correct=sum(targets[d] in v for d, v in seen.items()),
    )
    out.mkdir(exist_ok=False, parents=True)
    with (out / "episodes.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["username", "first", "last", "reset", "status", "events"])
        w.writerows(episodes)
    (out / "field.json").write_text(json.dumps(field, indent=2))
    (out / "inputs.json").write_text(json.dumps(hashes, indent=2))
    assigned = sample(a)
    control = replay(
        assigned, out / "controlled", start, end, set(targets), exact_timeout=True
    )
    scanner = replay(assigned, out / "scanner", start, end, set(targets))
    print("Scanner Lenient", scanner["lenient"])
    print(json.dumps(field, indent=2))
    for grade, s in control.items():
        print(grade, s)
    return field, control


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    validate(args.folder, args.output)
