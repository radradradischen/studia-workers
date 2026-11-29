"""Run a worker without exposing private API responses in public Actions logs."""
import subprocess
import sys

WORKERS = {
    "push": "push_worker.py",
    "tiss": "calendar_worker.py",
    "tuwel": "tuwel_github_worker.py",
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
        if result.returncode == 0:
            print(f"{name}: worker completed successfully.", flush=True)
            return 0
    except (OSError, subprocess.TimeoutExpired):
        pass
    print(f"{name}: worker failed or some operations failed; private details suppressed.", flush=True)
    return 1

if __name__ == "__main__":
    sys.exit(main())
