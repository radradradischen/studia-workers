"""Studia Web Push worker. Never print private data to public logs."""
import json
import os
import tempfile
import urllib.request
from pathlib import Path
from pywebpush import webpush, WebPushException
from py_vapid import Vapid
from requests.exceptions import RequestException

def main():
    try:
        base = os.environ["STUDIA_URL"].rstrip("/")
        headers = {"Authorization": "Bearer " + os.environ["PUSH_WORKER_SECRET"]}
        key = os.environ["VAPID_PRIVATE_KEY"].strip()
        subject = os.environ["VAPID_SUBJECT"].strip()
        if not key or not subject.startswith(("mailto:", "https:")):
            return 10
    except (KeyError, ValueError):
        return 10

    with tempfile.TemporaryDirectory(prefix="studia-vapid-") as tmp:
        try:
            if key.startswith("-----BEGIN"):
                key = key.replace("\\n", "\n")
                path = Path(tmp) / "private.pem"
                path.write_text(key + "\n", encoding="utf-8")
                path.chmod(0o600)
                Vapid.from_file(str(path))
                key = str(path)
            else:
                Vapid.from_string(key)
        except Exception:
            return 11

        try:
            request = urllib.request.Request(base + "/api/worker/due", headers=headers)
            with urllib.request.urlopen(request, timeout=30) as response:
                jobs = json.load(response)["jobs"]
        except Exception:
            return 12

        delivered = []
        errors = set()
        for job in jobs:
            try:
                webpush(
                    subscription_info=job["subscription"],
                    data=json.dumps({"title": job["title"], "body": job["body"], "url": job["url"]}),
                    vapid_private_key=key,
                    vapid_claims={"sub": subject},
                    timeout=20,
                )
                delivered.append({k: job[k] for k in ("task_id", "subscription_id", "reminder_key")})
            except WebPushException as exc:
                status = getattr(exc.response, "status_code", None)
                if status in (404, 410):
                    errors.add(13)
                elif status in (401, 403):
                    errors.add(14)
                elif status == 429:
                    errors.add(15)
                else:
                    errors.add(16)
            except (RequestException, TimeoutError, OSError):
                errors.add(15)
            except Exception:
                errors.add(16)

        if delivered:
            try:
                request = urllib.request.Request(
                    base + "/api/worker/ack",
                    data=json.dumps({"delivered": delivered}).encode("utf-8"),
                    headers={**headers, "Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(request, timeout=30) as response:
                    if response.status != 200:
                        return 17
            except Exception:
                return 17

        for code in (14, 16, 15, 13):
            if code in errors:
                return code
        return 0

if __name__ == "__main__":
    raise SystemExit(main())
