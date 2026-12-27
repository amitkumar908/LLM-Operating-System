"""Development examples for contextual intent and comparable state claims."""

import pytest
from test_phase61_grounding import assess

from nanobot.session.grounding import interpret


@pytest.mark.parametrize(
    ("question", "fields"),
    [
        ("Who is in charge of the kiln?", ["owner"]),
        ("What is the kiln service charge?", ["fee"]),
        ("Who is in charge of the kiln and what is the service charge?", ["owner", "fee"]),
        ("Who is leading the kiln assignment?", ["owner"]),
        ("Who manages the kiln test and what does it cost?", ["owner", "fee"]),
        ("Who should I contact regarding the kiln?", ["contact"]),
        ("Who leads the kiln, not its cost?", ["owner"]),
        ("Who paid the kiln service charge?", ["unknown"]),
        ("What is the completion status of the kiln?", ["status"]),
    ],
)
def test_contextual_fields(question, fields):
    assert [need.field for need in interpret(question)] == fields


@pytest.mark.parametrize(
    ("question", "lines", "status", "sources"),
    [
        (
            "Who is in charge of the kiln?",
            ["Pia is in charge of the kiln.", "The kiln fee is 4 credits."],
            "supported",
            1,
        ),
        (
            "Who manages the kiln and what is its fee?",
            ["Pia manages the kiln.", "The kiln fee is 4 credits."],
            "supported",
            2,
        ),
        ("Who should I contact regarding the kiln?", ["The kiln contact is Teo."], "supported", 1),
        (
            "Is there an additional charge for the kiln?",
            ["There is no additional charge for the kiln."],
            "supported",
            1,
        ),
        (
            "Is there an additional charge for the kiln?",
            ["The kiln fee is 4 credits."],
            "insufficient",
            0,
        ),
        (
            "What is the kiln charge?",
            ["Pia is in charge of the kiln budget of 20 credits."],
            "insufficient",
            0,
        ),
        (
            "When are night school applications due?",
            ["The night school deadline is 4 July."],
            "supported",
            1,
        ),
        (
            "When are night school applications due?",
            ["The night school appeal deadline is 4 July."],
            "insufficient",
            0,
        ),
        (
            "What is the kiln completion status?",
            ["The kiln status is complete.", "The kiln status is pending."],
            "conflicting",
            2,
        ),
        (
            "Is the kiln pending?",
            ["The kiln is pending.", "The kiln is complete."],
            "conflicting",
            2,
        ),
        (
            "What is the kiln status?",
            ["The kiln is completed.", "The kiln is complete."],
            "supported",
            2,
        ),
        (
            "What is the kiln status?",
            ["The kiln is in progress.", "The kiln is blocked."],
            "supported",
            2,
        ),
        (
            "What is the kiln status?",
            ["The kiln is cancelled.", "The kiln is not started."],
            "conflicting",
            2,
        ),
        (
            "What is the kiln status?",
            ["The kiln is not complete.", "The kiln is pending."],
            "supported",
            2,
        ),
        (
            "What is the kiln status?",
            ["The kiln is complete.", "The kiln is not complete."],
            "conflicting",
            2,
        ),
        ("What is the kiln status?", ["The kiln status is unknown."], "insufficient", 0),
        (
            "What is the kiln status?",
            ["The kiln was pending in 2020.", "The kiln was complete in 2024."],
            "supported",
            2,
        ),
        (
            "What is the kiln status?",
            ["The kiln was pending on Tuesday.", "The kiln was blocked on Friday."],
            "supported",
            2,
        ),
        (
            "What is the kiln status?",
            ["The draft kiln status is cancelled.", "The revised kiln status is complete."],
            "supported",
            2,
        ),
        (
            "What is the kiln status?",
            ["The kiln casting stage is complete.", "The kiln firing stage is pending."],
            "supported",
            2,
        ),
        (
            "What is the kiln North status?",
            ["The kiln North is complete.", "The kiln South is pending."],
            "supported",
            1,
        ),
        (
            "What is the kiln status?",
            ["The press is pending according to the kiln crew."],
            "insufficient",
            0,
        ),
        (
            "What is the kiln status?",
            ["If the kiln is complete, call the supervisor."],
            "insufficient",
            0,
        ),
    ],
)
def test_bound_claims(question, lines, status, sources):
    result, text, refs = assess(question, lines)
    assert result == status and len(refs) == sources
    if result == "conflicting":
        assert all(line in text for line in lines)
