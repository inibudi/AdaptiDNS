import os, sqlite3, re
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def live():
    return os.getenv("APPLY", "NO") == "YES"


def mysql():
    return bool(os.getenv("MYSQL_HOST"))


def mode():
    return "router" if live() else "simulation"


class Session:
    def __init__(self, conn):
        self.conn = conn

    def run(self, q, *args):
        c = self.conn.cursor(dictionary=True) if mysql() else self.conn.cursor()
        try:
            c.execute(q.replace("?", "%s") if mysql() else q, args)
            if c.description:
                return [dict(r) for r in c.fetchall()]
            return c.lastrowid
        finally:
            c.close()

    def one(self, *args):
        rows = self.run(*args)
        return rows[0] if rows else None

    def insert(self, table, **data):
        return self.run(
            f"INSERT INTO {table} ({','.join(data)}) VALUES ({','.join(['?'] * len(data))})",
            *data.values(),
        )


@contextmanager
def db(init=False):
    if live() and not mysql():
        raise RuntimeError("APPLY requires MySQL")
    if mysql():
        from mysql import connector

        con = connector.connect(
            pool_name="adaptidns",
            pool_size=8,
            host=os.environ["MYSQL_HOST"],
            database=os.environ["MYSQL_DATABASE"],
            user=os.environ["MYSQL_USER"],
            password=os.environ["MYSQL_PASSWORD"],
            connection_timeout=5,
        )
    else:
        con = sqlite3.connect(os.getenv("LAB_DB", str(ROOT / "lab.db")), timeout=10)
        con.row_factory = sqlite3.Row
    try:
        s = Session(con)
        if not init and s.one("SELECT mode_name FROM environment_guard WHERE id=1") != {
            "mode_name": mode()
        }:
            raise RuntimeError("Database mode mismatch")
        yield s
        con.commit()
    finally:
        con.close()


def migrate():
    with db(True) as s:
        s.run("CREATE TABLE IF NOT EXISTS migrations (name VARCHAR(120) PRIMARY KEY)")
        for file in sorted((ROOT / "database/migrations").glob("*.sql")):
            if file.name.endswith(".mysql.sql") and not mysql():
                continue
            if s.one("SELECT name FROM migrations WHERE name=?", file.name):
                continue
            sql = file.read_text()
            if not mysql():
                sql = re.sub(r",\s*INDEX [^\n]+?\)(?=,|\n)", "", sql)
                sql = re.sub(r" ENGINE=[^;]+", "", sql).replace(
                    "BIGINT NOT NULL AUTO_INCREMENT", "INTEGER"
                )
            for q in sql.split(";"):
                if q.strip():
                    s.run(q)
            s.insert("migrations", name=file.name)
        if not s.one("SELECT * FROM environment_guard"):
            s.insert("environment_guard", id=1, mode_name=mode())
    with db():
        pass
