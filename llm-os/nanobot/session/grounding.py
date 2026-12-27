"""Bounded extractive grounding for explicit facts in local documents."""

import re
from collections import defaultdict
from dataclasses import dataclass

from nanobot.session import status_claim
from nanobot.session.retrieval import STOPWORDS, words

ABSENT = "I found no current supporting excerpt in the selected documents."
# These expressions describe supported relations and value shapes, never workspace entities.
FACETS = {
    "deadline": r"deadlines?|due|submit(?:ted)?|submission dates?",
    "budget": r"budgets?|allocations?|funding",
    "fee": r"fees?|costs?|prices?|charges?|pricing",
    "owner": r"in charge(?: of)?|owners?(?:ship)?|owns?|lead(?:s|ing)?|led|manag(?:es?|ing|er)|responsib(?:le|ility)|assigned",
    "contact": r"contact(?: person)?",
    "location": r"where|location|venue|address|कहाँ|कहां|kahan",
    "status": r"(?:completion |task )?status(?:es)?|" + status_claim.STATE_WORDS,
    "day": r"when|days?|dates?|calendar|schedule|दिन",
    "refund": r"refund policy|refund policies|refund rules?",
}
# One left-to-right pass consumes the whole relation before another field can match inside it.
RELATION = re.compile("|".join(rf"(?P<{k}>\b(?:{v})\b)" for k, v in FACETS.items()), re.I)
EXCLUDED = re.compile(r"(?:,\s*|\s+(?:but|and)\s+)not\s+(?:its\s+|the\s+)?(.+)$", re.I)

GRAMMAR = (
    set(
        """please tell show give list compare between across two both their each all
report reports document documents file files plan plans notices notice register registers
recorded documented specified stated according about one ones mean choose regarding concerning
i say says applies apply across years year stages phases
take takes place held happens occurs held hosts happen must be been has have
it them they there are my also how much cost many person is on for
draft current revised original version versions final day days date dates
what which who whom whose when at by that from of the an a does
kitna hai kaun mein में है होती किस
""".split()
    )
    | STOPWORDS
)
QUALIFIER = re.compile(r"\b(draft|revised|original|final|current)\b", re.I)
DAY = r"(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day"
MONTH = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
DATES = re.compile(
    rf"\b(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}\s+{MONTH}(?:\s+\d{{4}})?|{MONTH}\s+\d{{1,2}}(?:,?\s+\d{{4}})?|{DAY})\b",
    re.I,
)
AMOUNT = re.compile(
    r"(?:[$€£₹]\s*\d[\d,.]*|\b\d[\d,.]*\s*(?:credits?|dollars?|euros?|rupees?|USD|EUR|INR)\b)", re.I
)
NAME = r"[A-Z][\w'-]*(?:\s+[A-Z][\w'-]*){0,2}"
OWNER = re.compile(
    rf"\b({NAME})\s+(?i:owns|leads|manages|is (?:leading|in charge of|responsible for))\b|\b(?i:owner|lead|manager)\s*(?i:is|:|=)\s*({NAME})\b|\b(?i:assigned to|owned by|led by|managed by)\s+({NAME})\b"
)
PLACE = re.compile(
    rf"\b(?i:located (?:in|at)|takes place (?:in|at)|at|venue is|location is|held in|held at)\s+({NAME})\b"
)
CONTACT = re.compile(rf"\b(?i:contact(?: person)? (?:is )?|point of contact is )({NAME})\b")


def normalize(word):
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    return (
        word[:-1]
        if len(word) > 3 and word.endswith("s") and not word.endswith(("us", "ss"))
        else word
    )


@dataclass(frozen=True)
class Need:
    field: str
    anchors: frozenset
    qualifier: str
    label: str


def interpret(question):
    text = question.strip(" ?.!").strip()
    # Comparisons such as “A and B project deadlines” need separate subject groups.
    peers = re.search(r"\b([A-Z][\w-]+) and ([A-Z][\w-]+)\b", text)
    if len(text) > 1024 or text.casefold().count(" and ") > 6:
        return []
    if peers:
        return [
            n
            for subject in peers.groups()
            for n in interpret_parts(text[: peers.start()] + subject + text[peers.end() :])
        ]
    return interpret_parts(text)


def followup_question(question, previous):
    """Carry a single earlier subject only for a reference with no new subject."""
    direct = re.sub(r"\b(?:does|did)\s+it\s+(?:mention|give|specify|list|contain)\b", " ", question, flags=re.I)
    needs = interpret(direct)
    if not needs or any(n.anchors or n.field == "unknown" for n in needs):
        return question
    subjects = {n.anchors for n in interpret(previous)}
    if len(subjects) != 1 or not next(iter(subjects)):
        return question
    return direct.strip(" ?.\t") + " for " + " ".join(sorted(subjects.pop())) + "?"


def interpret_parts(text):
    qualifiers = set(q.casefold() for q in QUALIFIER.findall(text))
    comparison = len(qualifiers) > 1 and bool(
        re.search(r"\b(and|versus|vs|compare|between)\b", text, re.I)
    )
    excluded = EXCLUDED.search(text)
    if excluded and RELATION.fullmatch(excluded[1]):
        text = text[: excluded.start()]
    parts = [text] if comparison else re.split(r"\s+(?:and|&)\s+", text, flags=re.I)
    needs = []
    shared = frozenset()
    for part in parts:
        matches = list(RELATION.finditer(part))
        fields = list(dict.fromkeys(m.lastgroup for m in matches))
        if re.match(r"\s*(?:who|whom|whose)\b", part, re.I):
            fields = [f for f in fields if f in {"owner", "contact"}]
        if "deadline" in fields and "day" in fields:
            fields.remove("day")
        clean = RELATION.sub(" ", part)
        anchors = frozenset(normalize(w) for w in words(clean) if w not in GRAMMAR)
        if not shared and fields and anchors:
            shared = anchors
        qualifier = QUALIFIER.search(part)
        qualifier = qualifier[0].lower() if qualifier and not comparison else ""
        for f in fields or ["unknown"]:
            needs.append(Need(f, anchors or shared, qualifier, part.strip()))
    # Leading short clauses can inherit a trailing subject (“fee and deadline of X”).
    return [Need(n.field, n.anchors or shared, n.qualifier, n.label) for n in needs]


def values(need, line, tokens):
    if not need.anchors:
        return ()
    missing = need.anchors - tokens
    if missing:
        # An application deadline can be stated as the named program's deadline.
        # Require adjacency to the actual deadline relation to exclude other milestones.
        if need.field != "deadline" or missing != {"application"}:
            return ()
        subject = need.anchors - missing
        if not subject or not any(
            re.search(r"\b" + re.escape(term) + r"\s+(?:deadline|due date)\b", line, re.I)
            for term in subject
        ):
            return ()
    if need.field == "unknown":
        # A literal property question may be answered by an explicit measurement.
        # Person, place and choice questions require their own relation.
        if (
            len(need.anchors) >= 2
            and re.search(r"\b(?:what|how many|how much)\b", need.label, re.I)
            and re.search(r"\b(?:is|are|measures?|requires?)\b", line, re.I)
        ):
            return tuple(re.findall(r"\b\d+(?:\.\d+)?\s+[a-zA-Z]+\b", line))
        return ()
    if need.qualifier and need.qualifier not in tokens:
        return ()
    if re.search(r"\b(?:unknown|unspecified|unassigned|undecided)\b", line, re.I):
        return ()
    field = need.field
    if field == "owner":
        return tuple(next(v for v in match if v) for match in OWNER.findall(line))
    if field == "contact":
        return tuple(CONTACT.findall(line))
    if field == "location":
        return tuple(PLACE.findall(line))
    if field in {"fee", "budget", "deadline", "refund"} and not any(
        match.lastgroup == field for match in RELATION.finditer(line)
    ):
        return ()
    if field in {"fee", "budget"}:
        amounts = tuple(AMOUNT.findall(line))
        if field == "fee" and not amounts and re.match(r"(?:is|are|does|do)\b", need.label, re.I):
            stated = re.search(
                r"\b(?:there (?:is|are)|incurs?|requires?)\s+(?P<article>no|an?|the)\s+(?:additional\s+)?(?:fees?|charges?)\b",
                line,
                re.I,
            )
            if stated:
                return ("waived" if stated["article"].lower() == "no" else "applies",)
        return amounts
    if field in {"day", "deadline"}:
        return tuple(DATES.findall(line))
    if field == "status":
        assertion = status_claim.claim(line, DATES)
        if assertion and re.match(r"(?:which|list|show)\b", need.label, re.I):
            requested = status_claim.STATE_MATCH.search(need.label)
            if requested and not assertion.possibilities <= status_claim.possibilities(
                requested[0]
            ):
                return ()
        if not assertion:
            return ()
        if not need.anchors <= {normalize(w) for w in words(assertion.subject_and_scope)}:
            return ()
        return (assertion,)
    if field == "refund":
        return (
            (line.strip(),)
            if re.search(r"\b(permits?|allows?|within|requires?|eligible|policy is)\b", line, re.I)
            else ()
        )
    return ()


def statements(text):
    return [
        part.strip()
        for part in re.split(
            r"\n+|;\s*|(?<=[.!?])\s+(?=[A-Z])|\s+(?:but|whereas)\s+|\s+and\s+(?=(?:the\s+)?[A-Za-z-]+(?:\s+[A-Za-z-]+){0,3}\s+(?:is|are|was|were)\b)",
            text,
        )
        if part.strip()
    ]


def passage_score(needs, text):
    """Count requested facts witnessed within a single statement, before applying K."""
    lines = [(line, {normalize(w) for w in words(line)}) for line in statements(text)]
    return sum(any(values(n, line, tokens) for line, tokens in lines) for n in needs)


def answer(question, selections):
    needs = interpret(question)
    groups = defaultdict(dict)
    blocks = {}
    seen = set()
    for hit, quote in selections:
        excerpt = hit["excerpt"]
        start = excerpt.index(quote)
        cursor = 0
        for line in statements(excerpt):
            position = excerpt.index(line, cursor)
            cursor = position + len(line)
            if cursor <= start or position >= start + len(quote):
                continue
            found = False
            tokens = {normalize(w) for w in words(line)}
            for i, need in enumerate(needs):
                extracted = values(need, line, tokens)
                if extracted:
                    if need.field == "status":
                        observation = extracted[0]
                        scope, allowed = observation.scope, observation.possibilities
                    else:
                        polarity = (
                            "negative"
                            if re.search(r"\b(?:not|never|no)\b", line, re.I)
                            else "affirmative"
                        )
                        scope = ()
                        allowed = {(polarity, *(v.casefold().strip(" .") for v in extracted))}
                    groups[i][scope] = groups[i].get(scope, allowed) & allowed
                    found = True
            key = (hit["document"], hit["start_line"], hit["citation"])
            if found and line not in seen:
                blocks.setdefault(key, (hit, []))[1].append(line)
                seen.add(line)
    if not blocks:
        if not needs or not any(n.anchors for n in needs):
            return "ambiguous", "Which subject or fact would you like me to verify?", []
        if all(n.field == "unknown" for n in needs) and re.search(
            r"\b(which|clarify)\b", question, re.I
        ):
            return "ambiguous", "Which subject or fact would you like me to verify?", []
        return "insufficient", ABSENT, []
    missing = [n.label for i, n in enumerate(needs) if not groups[i]]
    disputed = list(
        dict.fromkeys(
            n.field
            for i, n in enumerate(needs)
            if any(not allowed for allowed in groups[i].values())
        )
    )
    parts = []
    if disputed:
        parts.append(
            "The sources disagree about "
            + ", ".join(disputed)
            + ". Their authority or scope needs clarification."
        )
    if missing:
        parts.append(
            "I could only partially verify this request. Missing evidence for "
            + ", ".join(missing)
            + "."
        )
    evidence = []
    for hit, lines in blocks.values():
        evidence.append(hit)
        parts.append(
            f"{hit['path']} (lines {hit['start_line']}–{hit['end_line']})\n" + "\n".join(lines)
        )
    status = "conflicting" if disputed else "partial" if missing else "supported"
    return status, "\n\n".join(parts), evidence
