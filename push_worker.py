"""Studia Web Push worker. Runs in GitHub Actions, never in the browser."""
import json
import os
import urllib.request
from pywebpush import webpush, WebPushException
from requests.exceptions import RequestException

base = os.environ["STUDIA_URL"].rstrip("/")
headers = {"Authorization": "Bearer " + os.environ["PUSH_WORKER_SECRET"]}
request = urllib.request.Request(base + "/api/worker/due", headers=headers)
with urllib.request.urlopen(request, timeout=30) as response:
    jobs = json.load(response)["jobs"]

delivered = []
for job in jobs:
    try:
        webpush(
            subscription_info=job["subscription"],
            data=json.dumps({
                "title": job["title"],
                "body": job["body"],
                "url": job["url"],
            }),
            vapid_private_key=os.environ["VAPID_PRIVATE_KEY"],
            vapid_claims={"sub": os.environ["VAPID_SUBJECT"]},
            timeout=20,
        )
        delivered.append({
            key: job[key]
            for key in ("task_id", "subscription_id", "reminder_key")
        })
    except WebPushException as exc:
        print("Push delivery failed:", getattr(exc.response, "status_code", "unknown"))
    except (RequestException, TimeoutError, OSError) as exc:
        print("Push delivery temporarily failed (network):", type(exc).__name__)

if delivered:
    payload = json.dumps({"delivered": delivered}).encode("utf-8")
    request = urllib.request.Request(
        base + "/api/worker/ack",
        data=payload,
        headers={**headers, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        print("Acknowledged", len(delivered), "notifications; status", response.status)
else:
    print("No pushes delivered; pending jobs:", len(jobs))

if len(delivered) != len(jobs):
    raise SystemExit(1)
