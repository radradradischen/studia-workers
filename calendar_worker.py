"""Refresh each user's private TISS calendar via authenticated Studia endpoints."""
import json, os, urllib.request
base=os.environ["STUDIA_URL"].rstrip("/")
headers={"Authorization":"Bearer "+os.environ["PUSH_WORKER_SECRET"]}
with urllib.request.urlopen(urllib.request.Request(base+"/api/worker/calendars",headers=headers),timeout=30) as response:
    calendars=json.load(response)["calendars"]
ok=0
for entry in calendars:
    try:
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self,*args,**kwargs): return None
        opener=urllib.request.build_opener(NoRedirect)
        with opener.open(urllib.request.Request(entry["url"],headers={"User-Agent":"StudiaCalendar/4.0"}),timeout=25) as response:
            raw=response.read(2*1024*1024+1)
        if len(raw)>2*1024*1024: raise ValueError("Too large")
        ics=raw.decode("utf-8-sig")
        if "BEGIN:VCALENDAR" not in ics or "END:VCALENDAR" not in ics: raise ValueError("Invalid ICS")
        req=urllib.request.Request(base+"/api/worker/calendar-sync",data=json.dumps({"user_id":entry["user_id"],"ics":ics}).encode(),headers={**headers,"Content-Type":"application/json"},method="POST")
        with urllib.request.urlopen(req,timeout=30) as response:
            if response.status!=200: raise ValueError("Update rejected")
        ok+=1
    except Exception:
        print("Calendar synchronization failed for one account; details suppressed.")
print("Calendars refreshed:",ok,"/",len(calendars))

if ok != len(calendars):
    raise SystemExit(1)
