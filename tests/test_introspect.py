import sqlite3

import pytest
from sqlalchemy import create_engine, text

from dbsight.introspect import IntrospectionError, _check_read_only, _enforce_read_only, introspect


def _db(tmp_path):
    path = tmp_path / "app.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)")
    con.commit()
    con.close()
    return path


def test_sqlite_connection_is_read_only(tmp_path):
    engine = create_engine(f"sqlite:///{_db(tmp_path)}")
    _enforce_read_only(engine)
    with engine.connect() as conn:
        _check_read_only(conn, text)
        for stmt in ("INSERT INTO users (name) VALUES ('x')", "CREATE TABLE t (id INTEGER)", "DROP TABLE users"):
            with pytest.raises(Exception, match="readonly|read-only|query_only"):
                conn.execute(text(stmt))
            conn.rollback()
    engine.dispose()


def test_refuses_a_connection_that_is_not_read_only(tmp_path):
    engine = create_engine(f"sqlite:///{_db(tmp_path)}")  # enforcement skipped on purpose
    with engine.connect() as conn, pytest.raises(IntrospectionError, match="not read-only"):
        _check_read_only(conn, text)
    engine.dispose()


def test_introspect_still_reads_a_read_only_sqlite(tmp_path):
    path = _db(tmp_path)
    before = path.read_bytes()
    schema = introspect(f"sqlite:///{path}")
    assert [t.name for t in schema.tables] == ["users"] and schema.tables[0].row_count == 0
    assert path.read_bytes() == before


def test_missing_sqlite_file_is_an_error_not_a_new_database(tmp_path):
    missing = tmp_path / "typo.db"
    with pytest.raises(IntrospectionError, match="file not found"):
        introspect(f"sqlite:///{missing}")
    assert not missing.exists()
    assert introspect("sqlite://").tables == []  # in-memory databases are fine


def test_stops_when_read_only_cannot_be_set(tmp_path, monkeypatch):
    import dbsight.introspect as mod

    def refuse(conn, text):
        raise RuntimeError("SET TRANSACTION is not supported")
    monkeypatch.setattr(mod, "_is_read_only", refuse)
    with pytest.raises(IntrospectionError, match="Could not make the connection read-only .*SET TRANSACTION"):
        introspect(f"sqlite:///{_db(tmp_path)}")
