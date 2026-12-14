"""`socials profile export` reads another installation's database: it must never change a table's shape."""
from socials.db import scouter, targets
from socials.pipeline.context import profile_file


class FakeCursor:
    description = [("username",)]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, *a):
        pass

    def fetchall(self):
        return [("someone",)]


class FakeConn:
    def cursor(self):
        return FakeCursor()

    def close(self):
        pass


def boom(*a, **k):
    raise AssertionError("export tried to change the schema")


def test_export_never_creates_or_alters(monkeypatch):
    monkeypatch.setattr(scouter, "get_postgres_connection", lambda *a, **k: FakeConn())
    monkeypatch.setattr(targets, "get_postgres_connection", lambda *a, **k: FakeConn())
    monkeypatch.setattr(scouter, "create_table_if_not_exists", boom)
    monkeypatch.setattr(targets.InstagramTargetsStorage, "_ensure", boom)
    monkeypatch.setattr(scouter, "select_data", lambda *a, **k: [
        {"slug": "my-niche", "properties": {"global": {}}, "prompts": {"creator_context": {"niche": "x"}}}])
    text = profile_file.export_profile("my-niche")
    assert "someone" in text and "my-niche" in text
