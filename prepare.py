"""Create page snapshots from locally approved HTML or explicit public HTTPS URLs."""

import argparse, ipaddress, re, socket, ssl, http.client
from pathlib import Path
from bs4 import BeautifulSoup
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer


def clean(html):
    page = BeautifulSoup(html.encode("ascii", "ignore").decode(), "html.parser")
    text = re.sub(r"(?:https?://|www\.)\S+", " ", page.get_text(" ", strip=True))
    words = re.sub("[^a-zA-Z]+", " ", text).lower().split()
    stop = set(stopwords.words("english"))
    lemma = WordNetLemmatizer()
    return " ".join(lemma.lemmatize(w) for w in words if w not in stop)


def fetch(host):
    ip = socket.gethostbyname(host)
    if not ipaddress.ip_address(ip).is_global:
        raise ValueError("Public HTTPS only")
    conn = http.client.HTTPSConnection(host, timeout=8)
    try:
        conn.sock = ssl.create_default_context().wrap_socket(
            socket.create_connection((ip, 443), timeout=8), server_hostname=host
        )
        conn.request("GET", "/", headers={"User-Agent": "AdaptiDNS-research/2"})
        r = conn.getresponse()
        if r.status != 200 or r.headers.get_content_type() != "text/html":
            raise ValueError("Expected HTML 200 without redirects")
        return r.read(2000000).decode("utf8", "ignore")
    finally:
        conn.close()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("domain")
    choice = cli.add_mutually_exclusive_group(required=True)
    choice.add_argument("--html", type=Path)
    choice.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    name = args.domain.lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,248}\.[a-z]{2,}", name):
        raise ValueError("Expected a domain")
    text = clean(fetch(name) if args.fetch else args.html.read_text(encoding="utf8"))
    (Path(__file__).resolve().parent / "pages" / (name + ".txt")).write_text(
        text, encoding="utf8"
    )
