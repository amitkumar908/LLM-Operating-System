"""Compare explicit task-state assertions within their stated subject and time scope."""

import re
from dataclasses import dataclass

# Pending and blocked describe unfinished work at more than one possible stage.
STATES = {
    "completed": ("complete|completed|finished|done", {"done"}),
    "pending": ("pending|outstanding", {"waiting", "active", "blocked-waiting", "blocked-active"}),
    "open": ("open", {"waiting", "active", "blocked-waiting", "blocked-active"}),
    "closed": ("closed", {"done", "cancelled"}),
    "in progress": ("in progress|underway", {"active", "blocked-active"}),
    "not started": ("not (?:yet )?started", {"waiting", "blocked-waiting"}),
    "cancelled": ("cancell?ed", {"cancelled"}),
    "blocked": ("blocked", {"blocked-active", "blocked-waiting"}),
    "unknown": ("unknown|unspecified|undetermined", set()),
}
STATE_WORDS = "|".join(pattern for pattern, _ in STATES.values())
STATE_MATCH = re.compile(r"\b(?:" + STATE_WORDS + r")\b", re.I)
CANONICAL = [
    (re.compile(pattern, re.I), frozenset(allowed)) for pattern, allowed in STATES.values()
]
ALL = frozenset().union(*(allowed for _, allowed in CANONICAL))
ASSERTION = re.compile(
    r"\b(?:is|are|was|were|remains?|marked|has been|had been|status\s*[:=])\s+"
    r"(?:(?:currently|previously|now|still|already)\s+)?"
    r"(?P<value>(?:not\s+)?(?:" + STATE_WORDS + r"))\b",
    re.I,
)
PERIOD = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}|(?:19|20)\d{2}|(?:phase|stage|version|quarter)\s+[\w.-]+|"
    r"(?:last|this|next)\s+(?:week|month|year|quarter)|today|yesterday|draft|revised|original|final)\b",
    re.I,
)
PAST = re.compile(r"\b(?:was|were|had been|previously|formerly|historical(?:ly)?)\b", re.I)
CONDITIONAL = re.compile(r"\b(?:if|unless|whether|would|hypothetically)\b", re.I)
FILLER = frozenset(
    "the a an of for as at on in current currently now previously historical formerly status completion phase stage version report record shows reported that".split()
)


@dataclass(frozen=True)
class StatusClaim:
    scope: tuple
    possibilities: frozenset
    subject_and_scope: str


def possibilities(value):
    return next((a for p, a in CANONICAL if p.fullmatch(value)), frozenset())


def claim(line, dates):
    match = ASSERTION.search(line)
    if not match or CONDITIONAL.search(line):
        return None
    value = match["value"].lower()
    negated = value.startswith("not ") and not value.endswith("started")
    base = value.removeprefix("not ") if negated else value
    allowed = possibilities(base)
    if not allowed:
        return None
    # Keep the asserted subject, not just the words shared with the user's question.
    subject_text = line[: match.start()]
    subject = dates.sub(" ", PERIOD.sub(" ", subject_text))
    identity = tuple(w for w in re.findall(r"[\w-]+", subject.casefold()) if w not in FILLER)
    period = tuple(
        sorted(
            {t.casefold().rstrip(".") for pattern in (PERIOD, dates) for t in pattern.findall(line)}
        )
    )
    if not period and PAST.search(line):
        period = ("past",)
    return StatusClaim(
        (identity, period), ALL - allowed if negated else allowed, " ".join([subject_text, *period])
    )
