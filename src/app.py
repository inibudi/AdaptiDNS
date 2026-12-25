import os
from flask import Flask, session, request, render_template, redirect, abort, jsonify
from .database import db, mode, live
from .auth import verify
from .security import csrf, protect, headers
from .policy import change, GRADES


def create_app():
    app = Flask(__name__)
    key = os.environ["SESSION_KEY"]
    if len(key) < 32:
        raise ValueError("SESSION_KEY needs 32+ characters")
    app.config.update(
        SECRET_KEY=key,
        SESSION_COOKIE_SECURE=live() or os.getenv("HTTPS") == "YES",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=3600,
        MAX_CONTENT_LENGTH=4096,
    )
    app.before_request(protect)
    app.after_request(headers)
    app.jinja_env.globals.update(csrf=csrf)

    def account():
        with db() as s:
            a = s.one(
                "SELECT username,role_name FROM accounts WHERE username=?",
                session.get("user"),
            )
        if not a:
            abort(401)
        return a

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            user = verify(request.form["name"], request.form["password"])
            if not user:
                abort(401)
            session.clear()
            session.permanent = True
            session["user"] = user
            return redirect("/")
        return render_template("home.html", mode=mode())

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect("/login")

    @app.post("/policy")
    def policy():
        a = account()
        if a["role_name"] != "admin":
            abort(403)
        try:
            with db() as s:
                change(s, request.form["user"], request.form["grade"], a["username"])
        except KeyError:
            abort(400)
        return redirect("/")

    tables = {
        "policies": ("user_policy", "username"),
        "events": ("penalty_logs", "id"),
        "episodes": ("penalty_episodes", "id"),
        "audit": ("policy_audit", "id"),
        "dns": ("user_access", "id"),
        "bandwidth": ("bandwidth_logs", "id"),
        "actions": ("actions", "id"),
    }

    def read(s, a, k):
        if k not in tables:
            abort(404)
        t, col = tables[k]
        args = []
        cond = []
        if a["role_name"] == "user":
            cond.append("username=?")
            args.append(a["username"])
        if k == "episodes":
            cond.append("status!='reset'")
        where = " WHERE " + " AND ".join(cond) if cond else ""
        tail = "" if k in ("policies", "episodes") else " LIMIT 100"
        return s.run(f"SELECT * FROM {t}{where} ORDER BY {col} DESC{tail}", *args)

    @app.get("/api/<k>")
    def api(k):
        a = account()
        with db() as s:
            return jsonify(read(s, a, k))

    @app.get("/")
    def home():
        if not session.get("user"):
            return redirect("/login")
        a = account()
        k = request.args.get("view", "dns")
        with db() as s:
            data = read(s, a, k)
            policies = read(s, a, "policies")
            episodes = read(s, a, "episodes")
        return render_template(
            "home.html",
            actor=a,
            mode=mode(),
            tables=tables,
            view=k,
            rows=data,
            policies=policies,
            episodes=episodes,
            grades=GRADES,
        )

    @app.get("/healthz")
    def health():
        return "ok"

    @app.get("/readyz")
    def ready():
        try:
            with db() as s:
                s.run("SELECT username FROM accounts LIMIT 1")
        except Exception:
            return "unavailable", 503
        return "ok"

    @app.get("/api/stream")
    def stream():
        from flask import Response
        import time, json

        a = account()
        k = request.args.get("view", "dns")
        if k not in tables:
            abort(404)

        def updates():
            for i in range(20):
                with db() as s:
                    data = dict(
                        rows=read(s, a, k),
                        profiles=len(read(s, a, "policies")),
                        episodes=len(read(s, a, "episodes")),
                    )
                yield "data: " + json.dumps(data, default=str) + "\n\n"
                time.sleep(3)

        return Response(
            updates(), mimetype="text/event-stream", headers={"X-Accel-Buffering": "no"}
        )

    return app
