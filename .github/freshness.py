"""Dead-man's switch for the Mac, run on GitHub (OOP-63, OOP-78).

Template: install as .github/freshness.py in the public witness repo (oop-track-record),
next to .github/workflows/freshness.yml, which runs it every 30 minutes. Standard
library only.

The health check on the Mac can't alert when the Mac is off or asleep. This script looks
only at the witness repo:
- next_tipoffs.tsv: the first tip-off of each of the next clusters of games, written by
  publish_seals.py after every run (UTC times only, nothing else);
- the commit times of seals.tsv: when each run's seal was pushed.

Rule 1 (a game without a prediction): for every listed tip-off T, on the first check from
T - WARN_BEFORE (one check window of 30 min, so about 23 min before tip-off: still time to
wake the Mac and get a run witnessed before the game), alert if no seal was pushed in the
SEAL_WITHIN before. With the fixed runs (16:00 and 21:30 UTC) the newest seal can be 18 h
before a tip-off (a 15:30 UTC Sunday game is predicted by the 21:30 run the night
before), hence 20 h; with the dispatcher's pre-tip runs (OOP-69) about 1 h, and the
window can shrink to 3 h. While the Mac is off the
list on GitHub doesn't change, so each cluster it missed alerts once. Days without
games have no clusters, so no alert (24 Dec, the All-Star break: the old 30 h rule paged
falsely on those).

Rule 2 (backstop): if every listed tip-off is in the past and no seal was pushed for
MAX_HOURS, alert then and every REMIND_HOURS: the Mac has been off long enough for the
list to run out.

Stateless: each rule fires in one 30-minute window, so a delayed GitHub run can send
twice or skip once. Alerts page ("urgent") only 08:00-00:30 Romanian time, otherwise
they're normal. NTFY_TOPIC comes from the repo secret and is never printed.

Local use: python3 freshness.py --repo PATH [--now 2026-12-25T03:37Z] [--dry-run]
"""
import argparse
import os
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

WARN_BEFORE = timedelta(minutes=30)    # first check from tip-off - 30 min: cron at :07/:37 and
                                       # tip-offs on :00/:30, so the check runs at T - 23 min
WINDOW = timedelta(minutes=30)         # cron runs every 30 min
SEAL_WITHIN = timedelta(hours=20)      # a seal this close before tip-off counts; 3 h once the
                                       # dispatcher's pre-tip runs are live (OOP-69)
MAX_HOURS, REMIND_HOURS = 30, 6        # backstop when the list has run out
PAGE_TZ, PAGE_FROM, PAGE_UNTIL = "Europe/Bucharest", (8, 0), (0, 30)


def fmt(t):
    return f"{t:%d %b %H:%M}Z ({t.astimezone(ZoneInfo(PAGE_TZ)):%H:%M} local)"


def check(now, seals, tipoffs):
    """-> alert messages. seals: push times of seal commits; tipoffs: listed cluster starts."""
    msgs = []
    for t in sorted(tipoffs):
        start = t - WARN_BEFORE
        if start <= now < start + WINDOW and not any(t - SEAL_WITHIN <= s <= now for s in seals):
            msgs.append(f"No prediction pushed for the games at {fmt(t)}: no seal in the "
                        f"{SEAL_WITHIN.seconds // 3600} h before. The Mac may be off or asleep.")
    if tipoffs and max(tipoffs) >= now:
        return msgs
    last = max(seals) if seals else None
    if last is None:
        return msgs
    over = now - last - timedelta(hours=MAX_HOURS)
    if over >= timedelta(0) and over % timedelta(hours=REMIND_HOURS) < WINDOW:
        msgs.append(f"No new seal for {int((now - last).total_seconds() // 3600)} h and no upcoming "
                    "games listed: the Mac has probably been off since then.")
    return msgs


def read_repo(repo):
    out = subprocess.run(["git", "-C", repo, "log", "--format=%ct", "--", "seals.tsv"],
                         check=True, capture_output=True, text=True).stdout.split()
    seals = [datetime.fromtimestamp(int(x), timezone.utc) for x in out]
    tipoffs = []
    path = os.path.join(repo, "next_tipoffs.tsv")
    if os.path.exists(path):
        with open(path) as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#") and line[0].isdigit():
                    tipoffs.append(datetime.fromisoformat(line.split("\t")[0].replace("Z", "+00:00")))
    return seals, tipoffs


def priority(now):
    t = now.astimezone(ZoneInfo(PAGE_TZ))
    return "urgent" if (t.hour, t.minute) >= PAGE_FROM or (t.hour, t.minute) < PAGE_UNTIL else "default"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--now", help="UTC time to check as of (ISO); implies --dry-run")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="send a test message")
    a = ap.parse_args()
    now = datetime.fromisoformat(a.now.replace("Z", "+00:00")) if a.now else datetime.now(timezone.utc)
    seals, tipoffs = read_repo(a.repo)
    upcoming = [t for t in tipoffs if t >= now]
    print(f"now {fmt(now)}; newest seal {fmt(max(seals)) if seals else 'none'}; "
          f"next listed tip-off {fmt(min(upcoming)) if upcoming else 'none'}")
    msgs = check(now, seals, tipoffs)
    if a.force:
        msgs = [f"Test from GitHub: newest seal {fmt(max(seals)) if seals else 'none'}."]
    if not msgs:
        return
    prio = priority(now)
    for m in msgs:
        print(f"alert ({prio}): {m}")
    if a.dry_run or a.now:
        return
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        sys.exit("NTFY_TOPIC secret not set")
    for m in msgs:
        req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=m.encode(), method="POST",
                                     headers={"Title": "Oop (GitHub)", "Priority": prio, "Tags": "basketball"})
        urllib.request.urlopen(req, timeout=20).read()
    print("alert sent")


if __name__ == "__main__":
    main()
