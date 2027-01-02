"""Correct a false success found by the independent process-interruption case."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from prepare import API, substitute


def correct():
    store = API.parent / "session/run_store.py"
    substitute(
        store,
        "        outcome = reconcile(boundary, row)",
        """        # A separate save can produce the expected bytes on the same file identity.
        # A restarted process has no affirmative receipt for this file transaction.
        outcome = "uncertain" if row["operation"] == "restore" else reconcile(boundary, row)""",
    )
    substitute(
        API / "file_runs.py",
        "    except Exception:\n        outcome = repo.reconcile(state.boundary, intent)",
        '    except Exception:\n        outcome = "uncertain" if op == "restore" else repo.reconcile(state.boundary, intent)',
    )


if __name__ == "__main__":
    correct()
