"""Time the verified complete browser scenarios with their existing assertions."""

import functools
import runpy
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("phase-8.04")))
from fixture import private, save

# isort: split
import journeys

execute = runpy.run_path(str(HERE / "journey_extensions.py"))["execute"]

if __name__ == "__main__":
    with private() as folder:
        journeys.HERE = folder
        results = {}
        for key in "abcdefg":

            def wrap(fn, key):
                @functools.wraps(fn)
                def timed(*args):
                    start = time.perf_counter()
                    detail = execute(fn, key, *args)
                    results[key] = {
                        "seconds": round(time.perf_counter() - start, 3),
                        "assertions": detail,
                    }
                    return detail

                return timed

            setattr(
                journeys,
                "journey_" + key,
                wrap(getattr(journeys, "journey_" + key), key),
            )
        sys.argv = ["journeys.py", "production"]
        journeys.main()
        save(HERE / "journey-times.json", results)
