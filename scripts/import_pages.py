"""Optional offline snapshots from the same corpus. Do not use for independent evaluation."""

from urllib.parse import urlsplit
from train import MD5
from src.database import ROOT
from openpyxl import load_workbook
import hashlib, re

if __name__ == "__main__":
    src = ROOT / "dataset_scrap_2821.xlsx"
    if hashlib.md5(src.read_bytes()).hexdigest() != MD5:
        raise ValueError("Wrong corpus")
    wb = load_workbook(src, read_only=True, data_only=True)
    it = wb.active.values
    head = list(next(it))
    n = 0
    for row in it:
        url = str(row[head.index("url")])
        host = urlsplit(url if "://" in url else "//" + url).hostname
        text = row[head.index("contents")]
        if not host or not text or not re.fullmatch("[a-z0-9.-]{1,245}", host):
            continue
        file = ROOT / "pages" / (host + ".txt")
        if not file.exists():
            file.write_text(str(text), encoding="utf8")
            n += 1
    wb.close()
    print("New snapshots", n)
