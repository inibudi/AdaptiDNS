import re, os, time, ipaddress, logging
from datetime import datetime
from .database import db, ROOT
from .classifier import classify, rules
from .penalty_engine import record, dispatch
from .penalty_reset import scan
from predict import load


def process(line, now=None):
    match = re.search(
        r"query\[(?:A|AAAA)\]\s+([a-zA-Z0-9_.-]{1,254}) from ([0-9.]+)(?:\s|$)", line
    )
    if not match:
        return
    domain, ip = match.groups()
    ip = str(ipaddress.IPv4Address(ip))
    domain = domain.lower().rstrip(".")
    if not domain or ".." in domain:
        return
    with db() as s:
        pol = s.one(
            "SELECT p.* FROM accounts a JOIN user_policy p ON a.username=p.username WHERE a.ip_address=?",
            ip,
        )
    if not pol:
        return
    result = classify(domain, pol["sensitivity_grade"])
    kind = "background" if domain in rules["background"] else "direct"
    with db() as s:
        current = s.one("SELECT * FROM user_policy WHERE username=?", pol["username"])
        if current["policy_version"] != pol["policy_version"]:
            result = classify(domain, current["sensitivity_grade"])
        action = record(s, current, ip, domain, kind, result, now or datetime.utcnow())
    if action == "penalty":
        dispatch(now)
    return action


def main():
    import fcntl

    lock = open(os.getenv("ENGINE_LOCK", "/tmp/adaptidns-engine.lock"), "a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    load(ROOT / "model")
    path = os.environ["DNS_LOG"]
    log = None
    due = 0
    first = True
    while True:
        if time.monotonic() >= due:
            scan(datetime.utcnow())
            due = time.monotonic() + 60
        try:
            if log is None:
                log = open(path, errors="replace")
                if first:
                    log.seek(0, 2)
                first = False
            line = log.readline()
            if line:
                try:
                    process(line)
                except ValueError:
                    logging.exception("Invalid DNS record")
            else:
                st = os.stat(path)
                if (
                    st.st_ino != os.fstat(log.fileno()).st_ino
                    or st.st_size < log.tell()
                ):
                    log.close()
                    log = None
                time.sleep(0.25)
        except FileNotFoundError:
            time.sleep(1)


if __name__ == "__main__":
    main()
