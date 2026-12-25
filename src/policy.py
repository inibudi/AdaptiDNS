from datetime import datetime

GRADES = {"strict": 0.6, "moderate": 0.7, "lenient": 0.8, "monitor": 0.7}
LIMIT = {"judi": 7, "porno": 5, "penipuan": 9}


def decision(label, confidence, path, grade):
    if label not in LIMIT:
        return "allow" if label == "whitelist" else "abstain"
    if grade == "monitor":
        return "monitor"
    if path == "rule":
        return "confirm" if grade == "lenient" else "penalty"
    return (
        "penalty"
        if path == "svm" and confidence is not None and confidence >= GRADES[grade]
        else "abstain"
    )


def change(s, user, grade, actor):
    threshold = GRADES[grade]
    row = s.one(
        "SELECT * FROM user_policy WHERE username=?"
        + (" FOR UPDATE" if hasattr(s.conn, "start_transaction") else ""),
        user,
    )
    if not row:
        raise KeyError(user)
    ver = row["policy_version"] + 1
    now = datetime.utcnow()
    s.run(
        "UPDATE user_policy SET sensitivity_grade=?,threshold=?,enforcement_enabled=?,policy_version=?,updated_by=?,updated_at=? WHERE username=?",
        grade,
        threshold,
        int(grade != "monitor"),
        ver,
        actor,
        now,
        user,
    )
    s.insert(
        "policy_audit",
        username=user,
        actor=actor,
        old_grade=row["sensitivity_grade"],
        new_grade=grade,
        version_no=ver,
        changed_at=now,
    )
