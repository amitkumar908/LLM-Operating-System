"""Bounded, paired universal search on disposable workspaces."""

import time

from phase2_support import client_for

from nanobot.server import create_app


async def test_palette_scope_and_projection(tmp_path):
    root = tmp_path / "documents"
    root.mkdir()
    for folder in ("North", "South"):
        sub = root / folder
        sub.mkdir()
        (sub / "Atlas.txt").write_text("The capybara station is here. " + folder)
    (root / "credentials.json").write_text("synthetic protected marker")
    app = create_app(workspace=root, history_directory=tmp_path / "history")
    async with client_for(app) as c:
        store = app.state.history
        cid = store.create("Atlas मिशन")
        other = store.create("Other")
        store.remember(cid, "Atlas visible", "fact")
        store.remember(other, "Atlas private scope", "fact")
        store.remember(cid, "Atlas expired", "fact", expires=time.time() + 60)
        with store.tx(True) as db:
            db.execute("UPDATE memory SET expires=1 WHERE body='Atlas expired'")
        rid = store.begin(cid, "Private prompt")
        store.finish(rid, "completed")
        assert (
            await c.post(
                "/library/documents/index", json={"paths": ["North/Atlas.txt", "South/Atlas.txt"]}
            )
        ).is_success

        async def search(term, scope="All", conversation=cid):
            res = await c.post(
                "/library/palette-search",
                json=dict(term=term, scope=scope, conversation=conversation),
            )
            assert res.is_success, res.text
            return res.json()["items"]

        rows = await search("aTLAs")
        assert {r["id"] for r in rows if r["group"] == "Files"} == {
            "North/Atlas.txt",
            "South/Atlas.txt",
        }
        assert [r["title"] for r in rows if r["group"] == "Memory"] == ["Atlas visible"]
        assert [r["id"] for r in rows if r["group"] == "Tasks"] == [rid]
        assert "Private prompt" not in str(rows)
        assert (await search("मिशन", "Conversations"))[0]["id"] == cid
        hits = await search("capybara", "Documents")
        assert {r["path"] for r in hits} == {"North/Atlas.txt", "South/Atlas.txt"}
        assert "station is here" not in str(hits)
        (root / "North" / "Atlas.txt").write_text("Changed")
        assert [r["path"] for r in await search("capybara", "Documents")] == ["South/Atlas.txt"]
        assert await search("credentials", "Files") == []
        assert await search("Atlas", "Memory", "") == []
        missing = await search("Atlas", conversation="deleted-fixture")
        assert any(row["group"] == "Files" for row in missing)
        assert all(row["group"] != "Memory" for row in missing)
        assert await search("api_key=synthetic") == []
        exact = store.create("Atlas")
        for i in range(10):
            store.create("Atlas " + str(i))
        bounded = await search("atlas", "Conversations")
        assert len(bounded) == 6 and bounded[0]["id"] == exact
        assert len(store.export(cid)["runs"]) == 1
        c.headers.pop("Authorization")
        assert (await c.post("/library/palette-search", json={"term": "Atlas"})).status_code == 401
    separate = tmp_path / "separate"
    separate.mkdir()
    async with client_for(
        create_app(workspace=separate, history_directory=tmp_path / "history")
    ) as c:
        result = await c.post("/library/palette-search", json={"term": "Atlas"})
        assert result.json()["items"] == []
