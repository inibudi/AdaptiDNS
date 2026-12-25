import os, ssl
from .database import live


def set_limit(ip, rate, check_only=False):
    if not live():
        return
    import librouteros

    host = os.environ["ROS_HOST"]
    ctx = ssl.create_default_context(cafile=os.getenv("ROS_CA"))
    api = librouteros.connect(
        host=host,
        port=8729,
        username=os.environ["ROS_USER"],
        password=os.environ["ROS_PASSWORD"],
        ssl_wrapper=lambda sock: ctx.wrap_socket(sock, server_hostname=host),
    )
    try:
        queues = api.path("queue", "simple")

        def get():
            rows = [
                q
                for q in queues
                if q["name"] == "AdaptiDNS-" + ip and str(q["target"]) == ip + "/32"
            ]
            if len(rows) != 1 or str(rows[0].get("disabled")).lower() in (
                "true",
                "yes",
            ):
                raise ValueError("Dedicated queue missing or disabled")
            return rows[0]

        row = get()
        if check_only:
            return row["max-limit"]
        val = f"{rate}000000/{rate}000000"
        queues.update(**{".id": row[".id"], "max-limit": val})
        if str(get()["max-limit"]) != val:
            raise RuntimeError("Queue readback mismatch")
    finally:
        api.close()
