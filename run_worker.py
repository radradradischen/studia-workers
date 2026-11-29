"""Run a worker without exposing private API responses in public Actions logs."""
import subprocess
import sys

WORKERS = {
    "push": "push_worker.py",
    "tiss": "calendar_worker.py",
    "tuwel": "tuwel_github_worker.py",
}

PUSH_ERRORS = {
    10: "Missing or invalid VAPID configuration.",
    11: "Private VAPID key could not be loaded.",
    12: "Could not fetch pending reminders from Studia.",
    13: "At least one push subscription is expired or no longer exists (404/410).",
    14: "Push service rejected authorization (401/403); check VAPID key and subscription.",
    15: "Temporary network error or push service rate limit.",
    16: "Push delivery failed for another reason.",
    17: "Could not acknowledge delivered reminders to Studia.",
}

def main():
    if len(sys.argv) != 2 or sys.argv[1] not in WORKERS:
        return 2
    name = sys.argv[1]
    try:
        result = subprocess.run(
            [sys.executable, WORKERS[name]],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=360,
            check=False,
        )
        # Expired subscriptions are permanent failures for individual devices,
        # not a failure of the worker itself. Never acknowledge them as sent.
        if name == "push" and result.returncode == 13:
            print("::warning::push: Expired or missing subscriptions (404/410) skipped. Delivery to those devices is not confirmed.", flush=True)
            return 0
        if name == "push" and result.returncode in PUSH_ERRORS:
            print("push: " + PUSH_ERRORS[result.returncode], flush=True)
            return 1
        if result.returncode == 0:
            print(f"{name}: worker completed successfully.", flush=True)
            return 0
    except (OSError, subprocess.TimeoutExpired):
        pass
    print(f"{name}: worker failed or some operations failed; private details suppressed.", flush=True)
    return 1

if __name__ == "__main__":
    sys.exit(main())
