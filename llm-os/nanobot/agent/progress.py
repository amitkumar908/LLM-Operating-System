"""Optional run-owned checkpoints shared by the executor and provider retry loop."""
from contextvars import ContextVar

observer = ContextVar("desktop_run_observer", default=None)


def report(event):
    callback = observer.get()
    if callback is not None:
        callback(event)
