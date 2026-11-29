"""Run in GitHub Actions. Fetch each opted-in TUwel feed and send to Studia."""
import json
import os
import urllib.request
from urllib.parse import urlsplit

BASE = os.environ['STUDIA_URL'].rstrip('/')
TOKEN = os.environ['PUSH_WORKER_SECRET']
AUTH = {'Authorization': 'Bearer ' + TOKEN}
LIMIT = 2 * 1024 * 1024


def safe_url(url):
    try:
        p = urlsplit(url)
        return (
            p.scheme == 'https'
            and p.hostname == 'tuwel.tuwien.ac.at'
            and p.port in (None, 443)
            and not p.username
            and not p.password
            and not p.fragment
            and len(url) <= 2500
        )
    except ValueError:
        return False


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def get_ics(url):
    if not safe_url(url):
        raise ValueError('Invalid TUwel host')
    opener = urllib.request.build_opener(NoRedirect)
    with opener.open(
        urllib.request.Request(
            url,
            headers={'User-Agent': 'Studia-TUwel/4.3.1', 'Accept': 'text/calendar'},
        ),
        timeout=30,
    ) as response:
        raw = response.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError('ICS too large')
    ics = raw.decode('utf-8-sig')
    if not ics.startswith('BEGIN:VCALENDAR') or 'END:VCALENDAR' not in ics:
        raise ValueError('Not an ICS feed')
    return ics


def main():
    request = urllib.request.Request(BASE + '/api/worker/tuwel-calendars', headers=AUTH)
    with urllib.request.urlopen(request, timeout=30) as response:
        calendars = json.load(response)['calendars']
    success = 0
    for entry in calendars:
        try:
            ics = get_ics(entry['url'])
            body = json.dumps({'user_id': entry['user_id'], 'ics': ics}).encode('utf-8')
            request = urllib.request.Request(
                BASE + '/api/worker/tuwel-sync',
                data=body,
                method='POST',
                headers={**AUTH, 'Content-Type': 'application/json'},
            )
            with urllib.request.urlopen(request, timeout=45) as response:
                if response.status != 200:
                    raise ValueError('Server rejected sync')
            success += 1
        except Exception as error:
            print('TUwel import failed for one account:', type(error).__name__, flush=True)
    print('TUwel accounts synced:', success, '/', len(calendars))
    if calendars and success != len(calendars):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
