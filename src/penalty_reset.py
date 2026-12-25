from .database import db
from .penalty_engine import queue, dispatch


def scan(now):
    with db() as s:
        for e in s.run(
            "SELECT * FROM penalty_episodes WHERE status='active' AND reset_due_at<=?",
            now,
        ):
            queue(
                s,
                e["username"],
                e["ip_address"],
                10,
                e["current_event_id"],
                e["id"],
                "reset",
                now,
            )
            s.run(
                "UPDATE penalty_episodes SET status='reset_pending' WHERE id=?", e["id"]
            )
    dispatch(now)
