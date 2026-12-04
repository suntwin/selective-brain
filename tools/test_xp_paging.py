"""XP totals must keep counting after Supabase's 1,000-row page.

Supabase (PostgREST) returns at most 1,000 rows when a query sets no limit.
`select` therefore sees only the oldest events. `select_all` pages, and
`xp_total` has to use that or the number on Home, My Stars and the shop freezes.
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sb import data  # noqa: E402
from sb.store import SupabaseStore  # noqa: E402

PAGE = 1000


class _Resp:
    def __init__(self, data):
        self.data = data


class _Query:
    """Just enough of the Supabase query builder to enforce the 1,000-row cap."""

    def __init__(self, rows):
        self._rows = rows
        self._eq = {}
        self._order = None
        self._desc = False
        self._limit = None
        self._range = None

    def select(self, *_a, **_k):
        return self

    def eq(self, key, value):
        self._eq[key] = value
        return self

    def gte(self, *_a, **_k):
        return self

    def order(self, column, desc=False):
        self._order = column
        self._desc = desc
        return self

    def limit(self, n):
        self._limit = int(n)
        return self

    def range(self, start, end):
        self._range = (int(start), int(end))
        return self

    def execute(self):
        rows = [r for r in self._rows if all(r.get(k) == v for k, v in self._eq.items())]
        if self._order:
            rows = sorted(rows, key=lambda r: str(r.get(self._order)), reverse=self._desc)
        if self._range:
            start, end = self._range
            rows = rows[start:end + 1]
        elif self._limit:
            rows = rows[:self._limit]
        else:
            rows = rows[:PAGE]
        return _Resp(rows)


class _Client:
    def __init__(self, rows):
        self._rows = rows

    def table(self, _name):
        return _Query(self._rows)


def _events(n, uid="siyonah"):
    start = datetime(2026, 10, 3, tzinfo=timezone.utc)
    rows = []
    for i in range(n):
        rows.append({
            "id": f"e{i}",
            "user_id": uid,
            "amount": i + 1,  # unique, so a truncated sum cannot match the full sum
            "reason": "Vocab: practice" if i else "Daily check-in",
            "created_at": (start + timedelta(seconds=i)).isoformat(),
        })
    return rows


def _store(rows):
    store = SupabaseStore.__new__(SupabaseStore)
    store.client = _Client(rows)
    return store


def test_plain_select_drops_events_past_1000():
    rows = _events(1001)
    got = _store(rows).select("xp_events", eq={"user_id": "siyonah"}, order="created_at")
    assert len(got) == 1000
    assert got[-1]["amount"] == 1000  # the newest event (amount 1001) is missing
    assert sum(int(e["amount"]) for e in got) == 1000 * 1001 // 2


def test_select_all_pages_past_the_cap():
    rows = _events(1001) + _events(1, uid="someone-else")
    got = _store(rows).select_all("xp_events", eq={"user_id": "siyonah"}, order="created_at")
    assert len(got) == 1001
    assert [e["amount"] for e in got[:2]] == [1, 2]
    assert got[-1]["amount"] == 1001
    assert sum(int(e["amount"]) for e in got) == 1001 * 1002 // 2


def test_xp_total_includes_events_after_the_first_thousand():
    rows = _events(1100)
    data.store = lambda: _store(rows)
    try:
        assert data.xp_total("siyonah") == 1100 * 1101 // 2
        recent = data.xp_events("siyonah")[-12:]
        assert [e["amount"] for e in recent] == list(range(1089, 1101))
    finally:
        data.store = data.get_store


def main():
    test_plain_select_drops_events_past_1000()
    test_select_all_pages_past_the_cap()
    test_xp_total_includes_events_after_the_first_thousand()
    print("ok")


if __name__ == "__main__":
    main()
