"""Export replay input with user identifiers and domains. Keep output private."""

from src.database import db
from pathlib import Path
import csv

if __name__ == "__main__":
    path = Path("output")
    path.mkdir(exist_ok=True)
    with db() as s:
        rows = s.run(
            "SELECT access_time,username,domain,predicted_classification,classification_path,confidence,traffic_kind FROM user_access ORDER BY access_time,id"
        )
    if not rows:
        raise SystemExit("No records")
    with (path / "user_access.csv").open("x", newline="", encoding="utf8") as file:
        w = csv.DictWriter(file, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
