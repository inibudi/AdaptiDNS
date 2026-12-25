from datetime import datetime, timedelta
from .policy import decision, LIMIT
from .database import db
from .mikrotik_client import set_limit


def limit(n):
    return f"{n}M/{n}M"


def queue(s, user, ip, rate, event, episode, kind, now):
    s.run(
        "UPDATE user_access SET status='superseded' WHERE username=? AND status='pending'",
        user,
    )
    s.run(
        "UPDATE actions SET state='superseded' WHERE username=? AND state='pending'",
        user,
    )
    s.insert(
        "actions",
        username=user,
        ip_address=ip,
        target_rate=rate,
        event_id=event,
        episode_id=episode,
        kind=kind,
        state="pending",
        created_at=now,
    )


def dispatch(now=None):
    with db() as s:
        tasks = s.run("SELECT * FROM actions WHERE state='pending' ORDER BY id")
    for task in tasks:
        ip = task["ip_address"]
        try:
            set_limit(ip, task["target_rate"])
        except Exception as exc:
            with db() as s:
                s.run(
                    "UPDATE actions SET error_text=? WHERE id=?",
                    type(exc).__name__,
                    task["id"],
                )
            continue
        with db() as s:
            last = s.one(
                "SELECT new_bandwidth FROM bandwidth_logs WHERE username=? ORDER BY id DESC LIMIT 1",
                task["username"],
            )
            s.insert(
                "bandwidth_logs",
                username=task["username"],
                ip_address=ip,
                old_bandwidth=last["new_bandwidth"] if last else limit(10),
                new_bandwidth=limit(task["target_rate"]),
                change_type=task["kind"],
                change_time=now or datetime.utcnow(),
                penalty_event_id=task["event_id"],
                penalty_episode_id=task["episode_id"],
            )
            s.run(
                "UPDATE actions SET state='done',error_text=NULL WHERE id=?", task["id"]
            )
            if task["kind"] == "penalty":
                s.run(
                    "UPDATE user_access SET penalty_applied=1,status='processed' WHERE penalty_event_id=?",
                    task["event_id"],
                )
            else:
                s.run(
                    "UPDATE penalty_episodes SET status='reset',ended_at=? WHERE id=?",
                    now or datetime.utcnow(),
                    task["episode_id"],
                )
                s.run(
                    "UPDATE penalty_logs SET status='reset',reset_at=? WHERE id=?",
                    now or datetime.utcnow(),
                    task["event_id"],
                )


def record(s, pol, ip, domain, kind, result, now):
    user = pol["username"]
    grade = pol["sensitivity_grade"]
    label, prob, path = result
    action = decision(label, prob, path, grade)
    if not pol["enforcement_enabled"] and action == "penalty":
        action = "monitor"
    common = dict(username=user, ip_address=ip, sensitivity_grade=grade)
    info = dict(
        **common,
        threshold_used=pol["threshold"] if path == "svm" else None,
        confidence=None if prob is None else float(prob),
        classification_path=path,
        policy_version=pol["policy_version"],
    )
    extra = {}
    if action == "penalty":
        old = s.one(
            "SELECT * FROM penalty_episodes WHERE username=? AND status IN ('active','reset_pending')",
            user,
        )
        rate = LIMIT[label]
        before = old["current_limit"] if old else limit(10)
        after = limit(rate)
        due = now + timedelta(seconds=600)
        name = "AdaptiDNS-" + ip
        if old:
            eid = old["id"]
            s.run(
                "UPDATE penalty_logs SET status='superseded' WHERE id=?",
                old["current_event_id"],
            )
            s.run(
                "UPDATE penalty_episodes SET status='active',current_limit=?,current_penalty_type=?,sensitivity_grade=?,last_detection_at=?,reset_due_at=?,event_count=event_count+1 WHERE id=?",
                after,
                label,
                grade,
                now,
                due,
                eid,
            )
        else:
            eid = s.insert(
                "penalty_episodes",
                **common,
                started_at=now,
                last_detection_at=now,
                reset_due_at=due,
                current_penalty_type=label,
                current_limit=after,
                current_queue_id=name,
                event_count=1,
            )
        event = s.insert(
            "penalty_logs",
            **info,
            episode_id=eid,
            penalty_type=label,
            bandwidth_before=before,
            bandwidth_after=after,
            queue_id=name,
            applied_at=now,
        )
        s.run("UPDATE penalty_episodes SET current_event_id=? WHERE id=?", event, eid)
        queue(s, user, ip, rate, event, eid, "penalty", now)
        extra = dict(
            penalty_type=label,
            penalty_value=after,
            bandwidth_before=before,
            bandwidth_after=after,
            penalty_episode_id=eid,
            penalty_event_id=event,
            status="pending",
        )
    s.insert(
        "user_access",
        **info,
        **extra,
        domain=domain,
        traffic_kind=kind,
        access_time=now,
        predicted_classification=label,
        classification=label if action == "penalty" else "whitelist",
        enforcement_decision=action,
    )
    return action
