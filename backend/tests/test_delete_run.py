from app.store import Store


def test_delete_run_removes_run_and_its_data(tmp_path):
    store = Store(tmp_path / "t.sqlite3")
    keep = store.create_run("keep me", None)
    gone = store.create_run("delete me", None)
    store.add_event(gone, "step", {"name": "intake"})
    token = store.share_token(gone)

    assert store.delete_run(gone) is True
    assert store.get_run(gone) is None
    assert store.events_after(gone) == []
    assert store.run_for_token(token) is None
    assert [r["id"] for r in store.list_runs()] == [keep]
    assert store.delete_run(gone) is False
