"""Pushes sprints 14-23 to Jira and Bitbucket, and the sprint retro pages for sprints 1-22 to
Confluence (Component 4). Confluence holds retro pages only.

DRY RUN BY DEFAULT: without --push it prints what would be created and makes no network calls.

Run the stages in this order, since commits and pages reference real Jira keys:
    .venv/Scripts/python.exe scripts/push_performance_fixtures_extension.py jira --push
    .venv/Scripts/python.exe scripts/push_performance_fixtures_extension.py bitbucket --push
    .venv/Scripts/python.exe scripts/push_performance_fixtures_extension.py confluence --push

Add --limit N to create only the first N items for review. Every stage can be rerun safely:
Jira resumes from the state file (saved after each ticket), Bitbucket skips keys already in the
git log, and Confluence skips titles that already exist.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import stat
import subprocess
import sys
from datetime import date, datetime, time
from pathlib import Path
from urllib.parse import quote

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from push_performance_fixtures_bitbucket import CLONE_DIR, _person_email, _run_git  # noqa: E402
from push_performance_fixtures_confluence import ROUGH_SPRINT_NOTES, _build_page_body, _create_page  # noqa: E402
from push_performance_fixtures_jira import (  # noqa: E402
    STATE_FILE,
    _create_issue,
    _load_dotenv,
    _lookup_account_ids,
    _transition_issue,
)
from seed_performance_data import PEOPLE  # noqa: E402
from seed_performance_extension import (  # noqa: E402
    AS_OF,
    FIRST_NEW_INDEX,
    QUIET_SPRINT_NOTES,
    extension_sprints,
    extension_tickets,
    retro_discussion_html,
)

BACKUP_FILE = STATE_FILE.with_suffix(".before_extension.json")
ORIGINAL_TICKET_COUNT = 111


def _load_state() -> dict:
    return json.loads(STATE_FILE.read_text(encoding="utf-8"))


def _save_state(state: dict) -> None:
    # Write then rename, so an interrupted run can't leave a half-written file.
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    tmp.replace(STATE_FILE)


def _planned_tickets(state: dict) -> list:
    original = {t["summary"] for t in state["tickets"] if t["sprint_index"] < FIRST_NEW_INDEX}
    return extension_tickets(original)


def _state_with_planned(state: dict) -> list[dict]:
    """For previews only: existing tickets plus the not-yet-created ones under placeholder keys."""
    have = {t["summary"] for t in state["tickets"] if t["sprint_index"] >= FIRST_NEW_INDEX}
    return state["tickets"] + [_record(t, "KAN-?") for t in _planned_tickets(state) if t.summary not in have]


def _record(ticket, key: str) -> dict:
    return {
        "key": key,
        "summary": ticket.summary,
        "work_type": ticket.work_type,
        "service": ticket.service,
        "assignee": ticket.assignee.name,
        "sprint_index": ticket.sprint.index,
        "story_points": ticket.story_points,
        "status": ticket.status,
        "resolved_date": str(ticket.resolved_date) if ticket.resolved_date else None,
    }


def push_jira(push: bool, limit: int | None) -> None:
    state = _load_state()
    existing = {t["summary"]: t for t in state["tickets"] if t["sprint_index"] >= FIRST_NEW_INDEX}
    planned = _planned_tickets(state)
    todo = [t for t in planned if t.summary not in existing or existing[t.summary].get("pending_status")]
    print(f"{len(planned)} planned, {len(planned) - len(todo)} already in Jira, {len(todo)} to push.")
    todo = todo[:limit]

    if not push:
        for t in todo:
            print(f"  Sprint {t.sprint.index} | {t.assignee.name:12} | {t.work_type:5} | {t.status:11} | {t.summary}")
        return

    if not BACKUP_FILE.exists():
        shutil.copy2(STATE_FILE, BACKUP_FILE)
        print(f"Backed up state to {BACKUP_FILE.name}")

    calendar = {s["index"]: s for s in state["sprints"]}
    for s in extension_sprints():
        calendar[s.index] = {"index": s.index, "name": s.name, "start_date": str(s.start_date), "end_date": str(s.end_date)}
    state["sprints"] = [calendar[i] for i in sorted(calendar)]

    site = os.environ["ATLASSIAN_SITE_URL"].rstrip("/")
    auth = (os.environ["ATLASSIAN_EMAIL"], os.environ["ATLASSIAN_API_TOKEN"])
    with httpx.Client(auth=auth, timeout=30) as client:
        account_ids = _lookup_account_ids(client, site, PEOPLE)
        for i, ticket in enumerate(todo, start=1):
            record = existing.get(ticket.summary)
            if record is None:
                key = _create_issue(client, site, ticket, account_ids)
                # Saved before the transition: if that fails, the rerun finishes this ticket
                # rather than creating a second one.
                record = {**_record(ticket, key), "pending_status": True}
                state["tickets"].append(record)
                _save_state(state)
            _transition_issue(client, site, record["key"], ticket.status)
            del record["pending_status"]
            _save_state(state)
            if i % 10 == 0 or i == len(todo):
                print(f"  {i}/{len(todo)} (latest: {record['key']})")
    print("Jira done.")


def push_bitbucket(push: bool, limit: int | None) -> None:
    tickets = _load_state()["tickets"] if push else _state_with_planned(_load_state())
    done = [t for t in tickets if t["sprint_index"] >= FIRST_NEW_INDEX and t["status"] == "Done"]
    done.sort(key=lambda t: (t["resolved_date"], t["key"]))

    if not push:
        print(f"{len(done)} commits in total (keys already in the repo are skipped when pushing).")
        for t in done[:limit]:
            print(f"  {t['resolved_date']} | {t['assignee']:12} | {t['key']}: {t['summary']}")
        return
    if len(done) == 0 or any(t.get("pending_status") for t in tickets):
        raise SystemExit("Finish the jira stage first.")

    if CLONE_DIR.exists():
        def _clear_readonly(func, path, _exc_info):
            os.chmod(path, stat.S_IWRITE)
            func(path)

        shutil.rmtree(CLONE_DIR, onerror=_clear_readonly)

    email = os.environ["ATLASSIAN_EMAIL"]
    user, token = os.environ["BITBUCKET_USERNAME"], os.environ["BITBUCKET_APP_PASSWORD"]
    url = f"https://{quote(user, safe='')}:{quote(token, safe='')}@bitbucket.org/{os.environ['BITBUCKET_WORKSPACE']}/api-gateway.git"
    print("Cloning...")
    _run_git("clone", url, str(CLONE_DIR), cwd=ROOT)
    _run_git("config", "user.name", "Krishna Desai", cwd=CLONE_DIR)
    _run_git("config", "user.email", email, cwd=CLONE_DIR)

    log = subprocess.run(
        ["git", "log", "--format=%s"], cwd=CLONE_DIR, capture_output=True, text=True, encoding="utf-8", check=True
    )
    committed = {line.split(":", 1)[0] for line in log.stdout.splitlines()}
    todo = [t for t in done if t["key"] not in committed][:limit]
    people = {p.name: p for p in PEOPLE}

    for t in todo:
        # Seeded per key, so a ticket gets the same time of day however many runs it takes.
        rng = random.Random(t["key"])
        when = datetime.combine(date.fromisoformat(t["resolved_date"]), time(rng.randint(9, 17), rng.randint(0, 59)))
        git_date = when.strftime("%Y-%m-%dT%H:%M:%S")

        changelog = CLONE_DIR / "services" / t["service"] / "CHANGELOG.md"
        changelog.parent.mkdir(parents=True, exist_ok=True)
        if not changelog.exists():
            changelog.write_text(f"# {t['service']} changelog\n\n", encoding="utf-8")
        with changelog.open("a", encoding="utf-8") as f:
            f.write(f"- {t['resolved_date']} — {t['key']}: {t['summary']} ({t['assignee']})\n")

        author = f"{t['assignee']} <{_person_email(people[t['assignee']], os.environ['SYNTHETIC_EMPLOYEE_BASE_EMAIL'])}>"
        _run_git("add", str(changelog.relative_to(CLONE_DIR)), cwd=CLONE_DIR)
        _run_git(
            "commit", "--author", author, "-m", f"{t['key']}: {t['summary']}",
            cwd=CLONE_DIR, extra_env={"GIT_AUTHOR_DATE": git_date, "GIT_COMMITTER_DATE": git_date},
        )

    if todo:
        _run_git("push", "origin", "HEAD", cwd=CLONE_DIR)
    print(f"Bitbucket done: {len(todo)} commits pushed, {len(done) - len(todo)} skipped or left.")


def build_pages(state: dict, tickets: list[dict]) -> list[tuple[str, str]]:
    """(title, body) for one retro per finished sprint: 1-22. Sprint 23 is still running."""
    calendar = {s["index"]: s for s in state["sprints"]}
    for s in extension_sprints():
        calendar[s.index] = {"index": s.index, "start_date": str(s.start_date), "end_date": str(s.end_date)}
    ROUGH_SPRINT_NOTES.update(QUIET_SPRINT_NOTES)

    pages = []
    for index, sprint in sorted(calendar.items()):
        if date.fromisoformat(sprint["end_date"]) >= AS_OF:
            continue
        body = _build_page_body(sprint, [t for t in tickets if t["sprint_index"] == index])
        title = f"Sprint {index} Retro ({sprint['start_date']} to {sprint['end_date']})"
        pages.append((title, body + retro_discussion_html(index)))
    return pages


def push_confluence(push: bool, limit: int | None) -> None:
    state = _load_state()
    tickets = state["tickets"] if push else _state_with_planned(state)
    pages = build_pages(state, tickets)
    print(f"{len(pages)} pages.")

    if not push:
        for title, _ in pages[:limit]:
            print(f"  {title}")
        return
    if any(t.get("pending_status") for t in tickets) or len(tickets) < ORIGINAL_TICKET_COUNT + len(_planned_tickets(state)):
        raise SystemExit("Finish the jira stage first, so pages contain real ticket keys.")

    site = os.environ["ATLASSIAN_SITE_URL"].rstrip("/")
    auth = (os.environ["ATLASSIAN_EMAIL"], os.environ["ATLASSIAN_API_TOKEN"])
    with httpx.Client(auth=auth, timeout=30) as client:
        for title, body in pages[:limit]:
            if _create_page(client, site, "AP", title, body):
                print(f"  Created: {title}")
    print("Confluence done.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["jira", "bitbucket", "confluence"])
    parser.add_argument("--push", action="store_true", help="really create the data (default: dry run)")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    _load_dotenv(ROOT / ".env")
    stages = {"jira": push_jira, "bitbucket": push_bitbucket, "confluence": push_confluence}
    if not args.push:
        print("DRY RUN: nothing will be created.\n")
    stages[args.stage](args.push, args.limit)


if __name__ == "__main__":
    main()
