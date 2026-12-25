from src.database import ROOT, db, mode
from src.mikrotik_client import set_limit
from train import sha
from predict import predict
import os


def check():
    for line in (ROOT / "model/SHA256SUMS.txt").read_text().splitlines():
        digest, name = line.split()
        if sha(ROOT / "model" / name) != digest:
            raise ValueError(name)
    if (
        predict(ROOT / "model", (ROOT / "pages/sample.invalid.txt").read_text())[
            "label"
        ]
        != "judi"
    ):
        raise ValueError("Inference check failed")
    if os.getenv("FETCH") == "YES":
        from prepare import clean

        clean("website examples")
    with db() as s:
        for table in [
            "penalty_episodes",
            "user_access",
            "bandwidth_logs",
            "penalty_logs",
            "actions",
            "policy_audit",
            "user_policy",
        ]:
            s.run("SELECT * FROM " + table + " LIMIT 0")
        clients = s.run("SELECT ip_address FROM accounts WHERE ip_address IS NOT NULL")
        if not clients or not s.one(
            "SELECT username FROM accounts WHERE role_name='admin'"
        ):
            raise ValueError("Need admin and client")
        for row in clients:
            print(row["ip_address"], set_limit(row["ip_address"], 10, True))
    with open(os.environ["DNS_LOG"]):
        pass
    print("OK", mode())


if __name__ == "__main__":
    check()
