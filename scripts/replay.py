"""Replay logged classifications. Never connects to a router or database."""

import csv, argparse, json
from datetime import datetime, timedelta
from pathlib import Path
from src.policy import decision, GRADES, LIMIT


def stamp(v):
    return datetime.fromisoformat(v.replace(",", "."))


def replay(rows, out, start, end, targets=None, exact_timeout=False):
    rows = sorted(rows, key=lambda r: stamp(r["access_time"]))
    out.mkdir(parents=True, exist_ok=False)
    summary = {}
    with (out / "decisions.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            [
                "profile",
                "source_row",
                "decision",
                "episode",
                "limit_mbps",
                "path",
                "traffic",
                "label",
                "confidence",
                "original_path",
            ]
        )
        for grade in GRADES:
            active = {}
            count = dict(
                queries=0,
                events=0,
                episodes=0,
                resets=0,
                missing_confirmation=0,
                rule=0,
                svm=0,
                background=0,
                direct=0,
                unknown=0,
                judi=0,
                porno=0,
                penipuan=0,
            )
            hits = set()
            tick = start

            def advance(now):
                nonlocal tick
                if exact_timeout:
                    for user, (due, _) in list(active.items()):
                        if due <= now:
                            del active[user]
                            count["resets"] += 1
                    return
                while tick <= now:
                    for user, (due, _) in list(active.items()):
                        if due <= tick:
                            del active[user]
                            count["resets"] += 1
                    tick += timedelta(seconds=60)

            for i, r in enumerate(rows):
                now = stamp(r["access_time"])
                if now < start or now > end:
                    continue
                advance(now)
                u = r["username"]
                path = {"fast": "rule", "slow": "svm"}.get(
                    r["classification_path"], r["classification_path"]
                )
                label = r.get("predicted_classification") or r["classification"]
                conf = float(r["confidence"]) if r.get("confidence") else None
                action = decision(label, conf, path, grade)
                if action == "confirm":
                    if r.get("svm_label") and r.get("svm_confidence"):
                        label = r["svm_label"]
                        path = "svm"
                        action = decision(
                            label, float(r["svm_confidence"]), path, grade
                        )
                    else:
                        count["missing_confirmation"] += 1
                        action = "abstain"
                kind = r.get("traffic_kind", "unknown")
                if kind not in ("direct", "background"):
                    kind = "unknown"
                count[kind] += 1
                count["queries"] += 1
                if action == "penalty":
                    count["events"] += 1
                    count[path] += 1
                    count[label] += 1
                    if u not in active:
                        count["episodes"] += 1
                    active[u] = (
                        now + timedelta(seconds=600),
                        active.get(u, (None, count["episodes"]))[1],
                    )
                    if targets and r["domain"] in targets:
                        hits.add(r["domain"])
                writer.writerow(
                    [
                        grade,
                        i + 1,
                        action,
                        active[u][1] if u in active else "",
                        LIMIT[label] if action == "penalty" else "",
                        path,
                        kind,
                        label,
                        conf,
                        r["classification_path"],
                    ]
                )
            advance(end)
            count.update(
                active=len(active),
                changes=count["events"] + count["resets"],
                detected_targets=len(hits) if targets else None,
            )
            summary[grade] = count
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("csv", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--start", type=stamp, required=True)
    p.add_argument("--end", type=stamp, required=True)
    p.add_argument("--targets", type=Path)
    p.add_argument("--controlled", action="store_true")
    from scripts.controlled import sample

    p.add_argument("--exact-timeout", action="store_true")
    a = p.parse_args()
    with a.csv.open(encoding="utf-8-sig") as f:
        print(
            replay(
                sample(list(csv.DictReader(f)))
                if a.controlled
                else list(csv.DictReader(f)),
                a.out,
                a.start,
                a.end,
                set(a.targets.read_text().splitlines()) if a.targets else None,
                exact_timeout=a.exact_timeout,
            )
        )
