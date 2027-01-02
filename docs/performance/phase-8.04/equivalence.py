"""Verify directory projection parity for page boundaries, nesting, ties and filters."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fixture import original, private, save
from nanobot.api.application import create_app
from nanobot.api.workspace import browse


def run(root):
    docs = root / "files"
    docs.mkdir()
    (docs / "Nested").mkdir()
    (docs / "Empty").mkdir()
    for name in ("Nest", "Nested", "Empty"):
        parent = docs / name
        if name == "Nest":
            parent = docs
        if name == "Empty":
            continue
        for leaf in ("Straße.md", "STRASSE.md", "जल.txt", "A.txt", "b.json"):
            (parent / leaf).write_text("Survey", encoding="utf8")
    app = create_app(workspace=docs, history_directory=root / "history")
    import asyncio

    async def compare():
        checks = 0
        baseline = original("nanobot.api.workspace", "browse")
        async with app.router.lifespan_context(app):
            for path in ("", "Nested", "Empty", "A.txt"):
                for offset in (0, 1, 4, 200):
                    for desc in (False, True):
                        for term, recursive, order, kind in (
                            ("", False, "name", "all"),
                            ("", True, "name", "all"),
                            ("st", True, "match", "all"),
                            ("", False, "modified", "all"),
                            ("", False, "type", "folders"),
                            ("s", False, "name", "documents"),
                        ):
                            args = (
                                app.state,
                                path,
                                2,
                                offset,
                                term,
                                recursive,
                                order,
                                desc,
                                kind,
                            )
                            assert browse(*args) == baseline(*args)
                            checks += 1
        return {"identical_complete_responses": checks}

    return asyncio.run(compare())


if __name__ == "__main__":
    with private() as root:
        save(HERE / "directory-equivalence.json", run(root))
