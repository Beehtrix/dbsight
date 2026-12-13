"""A tiny table is not evidence that the index is useless (#26)."""

from test_analysis import _used, tbl

from dbsight.analysis import Thresholds, analyze
from dbsight.model import Index, Schema


def _unused(schema, thresholds=None):
    return [f for f in analyze(schema, thresholds=thresholds).findings if f.rule == "unused-index"]


def _settings(rows, **index):
    return _used(tbl("settings", cols=("id", "name"), rows=rows,
                     indexes=[Index("ix_settings_name", ["name"], scans=0, **index)]),
                 reads=400)


def test_tiny_table_is_skipped():
    # Postgres reads a 20-row table whole, so "never scanned" says nothing.
    assert not _unused(Schema(tables=[_settings(20)], dialect="postgresql", stats_days=40))


def test_threshold_is_the_small_table_rows_one():
    schema = Schema(tables=[_settings(20)], dialect="postgresql", stats_days=40)
    assert not _unused(schema)
    # Lower the threshold below the table and the finding comes back.
    assert _unused(schema, thresholds=Thresholds(small_table_rows=10))


def test_tiny_table_with_a_large_index_is_still_reported():
    # An index that takes most of a tiny table is bloat, not a planner choice.
    t = _settings(20, size_bytes=40_000)
    t.total_bytes = 8_000
    [f] = _unused(Schema(tables=[t], dialect="postgresql", stats_days=40))
    assert f.severity == "low"
