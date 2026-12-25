from src.database import live, mysql, ROOT, db
from src.main_system import process

if __name__ == "__main__":
    if live() or mysql():
        raise SystemExit("SQLite simulation only")
    with db() as s:
        if not s.one("SELECT * FROM accounts WHERE ip_address='192.0.2.1'"):
            raise SystemExit("Register demo 192.0.2.1 first")
    for line in (ROOT / "examples/dnsmasq.log").read_text().splitlines():
        print(process(line))
