import re, ipaddress, getpass, argparse
from werkzeug.security import generate_password_hash, check_password_hash
from .database import db


def create(name, role, password, ip=None):
    if (
        not re.fullmatch("[a-z0-9_-]{1,50}", name)
        or len(password) < 12
        or role not in ("admin", "operator", "user")
    ):
        raise ValueError("Invalid account or password under 12 characters")
    if role == "user" and not ip:
        raise ValueError("IP required")
    if ip:
        ip = str(ipaddress.IPv4Address(ip))
    with db() as s:
        s.insert(
            "accounts",
            username=name,
            role_name=role,
            password_hash=generate_password_hash(
                password, method="pbkdf2:sha256:1000000"
            ),
            ip_address=ip,
        )
        if ip:
            s.insert("user_policy", username=name)


def verify(name, password):
    from time import time
    from .database import mysql

    with db() as s:
        a = s.one(
            "SELECT * FROM accounts WHERE username=?"
            + (" FOR UPDATE" if mysql() else ""),
            name,
        )
        if not a:
            return
        g = s.one("SELECT * FROM login_guard WHERE username=?", name)
        if g and g["locked_until"] > time():
            return
        if check_password_hash(a["password_hash"], password):
            s.run("DELETE FROM login_guard WHERE username=?", name)
            return a["username"]
        n = 1 + (g["failures"] if g and not g["locked_until"] else 0)
        s.run(
            "REPLACE INTO login_guard VALUES (?,?,?)",
            name,
            n,
            time() + 300 if n >= 5 else 0,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("role", choices=["admin", "operator", "user"])
    p.add_argument("name")
    p.add_argument("--ip")
    a = p.parse_args()
    create(a.name, a.role, getpass.getpass("Password (12+): "), a.ip)
