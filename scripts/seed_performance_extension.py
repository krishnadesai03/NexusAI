"""Synthetic data GENERATOR for sprints 14-23 (2026-08-06 to 2026-12-23), continuing the original
13 sprints. Pure Python, no API calls. Same four people, no new employees.

Kept apart from generate_tickets() on purpose: that function's fixed random seed is what maps
the original tickets to KAN-2..KAN-112, and its last sprint is generated as "in progress", so
raising SPRINT_COUNT there would silently change existing tickets.

AS_OF is fixed rather than date.today(), so a rerun always produces the same data and can resume.

Usage (preview only):
    .venv/Scripts/python.exe scripts/seed_performance_extension.py
"""

from __future__ import annotations

import random
from collections import Counter
from datetime import date, timedelta
from html import escape

from seed_performance_data import (
    BASE_CAPACITY,
    PEOPLE,
    SERVICES,
    SPRINT_LENGTH_DAYS,
    TITLE_TEMPLATES,
    Sprint,
    Ticket,
    _pick_story_points,
    _pick_work_type,
)

EXTENSION_SEED = 2026
AS_OF = date(2026, 12, 14)
FIRST_NEW_INDEX = 14
FIRST_NEW_START = date(2026, 8, 6)  # the day after Sprint 13 ends
NEW_SPRINT_COUNT = 10  # 14-22 are finished, 23 is in progress on AS_OF

# One deliberate quiet sprint, same idea as ROUGH_SPRINTS in the original data.
QUIET_SPRINTS = {("Jordan Lee", 18)}
QUIET_SPRINT_NOTES = {("Jordan Lee", 18): "Jordan was on vacation for this sprint."}

# Hand-written discussion per finished sprint: (went well, could be better, action item).
RETRO_DISCUSSION = {
    14: ("Pairing on leftover work cleared questions quickly.", "Leftovers from Sprint 13 were not clearly handed over.", "Add a short status comment to every ticket that moves to the next sprint."),
    15: ("Agreeing on one retry policy stopped several repeated discussions.", "Two services were changed without telling QA.", "Post in the team channel before changing shared client settings."),
    16: ("New log fields made it faster to trace a request across services.", "Some alerts were too noisy and got muted.", "Review alert thresholds once per sprint."),
    17: ("Frontend handover before the vacation was well prepared.", "Flaky tests slowed down several merges.", "Quarantine flaky tests the same day and open a bug."),
    18: ("Backend and QA worked without frontend support and kept their pace.", "Small UI requests had to wait for Jordan to return.", "Have at least one other person able to release frontend fixes."),
    19: ("Frontend backlog from the previous sprint was sorted on the first day.", "Estimates for UI work were too optimistic.", "Include accessibility and mobile checks in frontend estimates."),
    20: ("Load tests ran early enough to act on the results.", "Staging data was too small for realistic results.", "Refresh staging data before each load test."),
    21: ("Fixes from load testing were small and easy to review.", "Reviews piled up at the end of the sprint.", "Aim to review pull requests within one working day."),
    22: ("Keeping changes small around Thanksgiving meant no rushed deploys.", "The short week was not considered when planning.", "Plan holiday sprints with reduced capacity."),
}

def extension_sprints() -> list[Sprint]:
    sprints = []
    for i in range(NEW_SPRINT_COUNT):
        start = FIRST_NEW_START + timedelta(days=i * SPRINT_LENGTH_DAYS)
        index = FIRST_NEW_INDEX + i
        end = start + timedelta(days=SPRINT_LENGTH_DAYS - 1)
        sprints.append(Sprint(index, f"Sprint {index}", start, end, is_current=start <= AS_OF <= end))
    return sprints


def _weekdays(start: date, end: date) -> list[date]:
    days = [start + timedelta(days=n) for n in range((end - start).days + 1)]
    return [d for d in days if d.weekday() < 5]


def extension_tickets(used_summaries: set[str]) -> list[Ticket]:
    """`used_summaries`: titles already in Jira, which are skipped so every new title is unique.
    Uniqueness is also what lets the push script resume by title after a partial run."""
    rng = random.Random(EXTENSION_SEED)
    used = set(used_summaries)
    tickets = []

    for sprint in extension_sprints():
        for person in PEOPLE:
            if (person.name, sprint.index) in QUIET_SPRINTS:
                continue
            for _ in range(max(1, round(BASE_CAPACITY[person.role] * rng.gauss(1.0, 0.2)))):
                while True:
                    work_type = _pick_work_type(person.role, rng)
                    service = rng.choice(SERVICES)
                    summary = rng.choice(TITLE_TEMPLATES[(person.role, work_type)]).format(service=service)
                    if summary not in used:
                        break
                used.add(summary)

                # Nothing may be dated after AS_OF: a commit from next week would look broken.
                last_day = min(sprint.end_date, AS_OF - timedelta(days=1)) if sprint.is_current else sprint.end_date
                days = _weekdays(sprint.start_date, last_day)
                status = (
                    rng.choices(["Done", "In Progress", "To Do"], weights=[0.3, 0.4, 0.3])[0]
                    if sprint.is_current
                    else "Done"
                )
                created = rng.choice(days[: max(1, len(days) - 2)])
                resolved = None
                if status == "Done":
                    resolved = rng.choice([d for d in days if d > created][:4] or [created])

                tickets.append(
                    Ticket(
                        summary=summary,
                        work_type=work_type,
                        service=service,
                        assignee=person,
                        reporter=person if person.role != "qa" else rng.choice(PEOPLE),
                        sprint=sprint,
                        story_points=_pick_story_points(work_type, rng),
                        status=status,
                        created_date=created,
                        resolved_date=resolved,
                    )
                )
    return tickets


def retro_discussion_html(sprint_index: int) -> str:
    if sprint_index not in RETRO_DISCUSSION:
        return ""
    well, better, action = RETRO_DISCUSSION[sprint_index]
    return (
        f"\n<h3>What went well</h3><p>{escape(well)}</p>"
        f"\n<h3>What could be better</h3><p>{escape(better)}</p>"
        f"\n<h3>Action item</h3><p>{escape(action)}</p>"
    )


def _preview() -> None:
    tickets = extension_tickets(set())
    print(f"{len(tickets)} tickets (titles may differ from a real push, which also skips existing Jira titles)")
    for sprint in extension_sprints():
        mine = [t for t in tickets if t.sprint.index == sprint.index]
        people = Counter(t.assignee.name for t in mine)
        print(f"  {sprint.name} {sprint.start_date} to {sprint.end_date}: {dict(people)} {dict(Counter(t.status for t in mine))}")


if __name__ == "__main__":
    _preview()
