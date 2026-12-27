"""Minimal projections for the paired desktop. No prompt, path, receipt or answer fields."""

import sqlite3
from collections import deque
from time import time

from nanobot.api.library import storage
from nanobot.session.storage import ConflictError


class SessionNotices:
    """Connector decisions have no SQLite run. Retain only their bounded lifecycle."""

    def __init__(self, history=None):
        self.since = time()
        self.floor = None
        if history is not None and history.lease:
            try:
                with history.tx() as db:
                    self.floor = db.execute(
                        "SELECT coalesce(max(seq),0) FROM run_event"
                    ).fetchone()[0]
            except (OSError, ValueError, sqlite3.Error, ConflictError):
                # Pairing still works when history is temporarily unavailable.
                pass
        self.sequence = 0
        self.external = deque(maxlen=64)

    def record(self, run, kind):
        self.sequence += 1
        self.external.append(dict(seq=self.sequence, run=run, kind=kind, at=time(), external=True))


def page(request, after):
    state = request.app.state
    session = state.sessions.notices
    with storage(request) as history, history.tx() as db:
        newest = db.execute("SELECT coalesce(max(seq),0) FROM run_event").fetchone()[0]
        after = max(after, session.floor or 0)
        # The center retains only 64 items. Choose the newest eligible transitions
        # during catch-up, then deliver them in chronological order.
        rows = (
            db.execute(
                """
            SELECT e.seq,e.run,e.at,r.conversation,a.origin,
                   CASE WHEN e.kind='awaiting_approval' THEN 'pending'
                        WHEN e.kind='approval_accepted' THEN 'accepted'
                        WHEN e.kind IN ('failed','cancelled') AND r.error='approval_expired' THEN 'expired'
                        WHEN i.run IS NOT NULL AND e.kind IN ('completed','failed') THEN 'operation_'||e.kind
                        ELSE e.kind END kind
            FROM run_event e JOIN run r ON r.id=e.run
            LEFT JOIN approval_record a ON a.run=r.id LEFT JOIN file_intent i ON i.run=r.id
            WHERE e.seq>? AND e.at>=? AND (r.conversation NOT GLOB '@*' OR r.conversation='@rehearsal')
            AND e.kind IN ('awaiting_approval','approval_accepted','completed','failed','cancelled',
                           'rejected','interrupted','uncertain')
            ORDER BY e.seq DESC LIMIT 64
        """,
                (after, session.since if session.floor is None else 0),
            ).fetchall()
            if newest > after
            else []
        )
    return dict(
        cursor=newest, items=[dict(r) for r in reversed(rows)], external=list(session.external)
    )
