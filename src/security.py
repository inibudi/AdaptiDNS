import secrets
from flask import session, request, abort


def csrf():
    if "token" not in session:
        session["token"] = secrets.token_hex(32)
    return session["token"]


def protect():
    if request.method == "POST" and not secrets.compare_digest(
        csrf(), request.form.get("csrf", "")
    ):
        abort(403)


def headers(r):
    r.headers["Cache-Control"] = "no-store"
    r.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'"
    )
    return r
