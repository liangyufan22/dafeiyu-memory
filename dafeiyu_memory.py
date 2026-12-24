"""Standalone layered long-term memory backed by SQLite."""
from __future__ import annotations

import argparse
import re
import sqlite3
import tempfile
import time
from pathlib import Path

KINDS = {"facts", "episodes", "knowledge", "journal", "core", "profile"}


def _bigrams(text: str) -> set[str]:
    text = text.lower()
    grams = set(re.findall(r"[a-z0-9_]+", text))
    han = re.findall(r"[\u4e00-\u9fff]", text)
    for i in range(len(han) - 1):
        grams.add(han[i] + han[i + 1])
    return grams


class MemoryStore:
    def __init__(self, path: str | Path = ":memory:"):
        self.path = str(path)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scope TEXT NOT NULL,
                kind TEXT NOT NULL,
                content TEXT NOT NULL,
                importance REAL NOT NULL DEFAULT 1.0,
                created REAL NOT NULL
            )"""
        )
        self.conn.commit()

    def add(self, scope: str, kind: str, content: str, importance: float = 1.0) -> int:
        if kind not in KINDS:
            raise ValueError(f"kind must be one of {sorted(KINDS)}")
        if not content.strip():
            raise ValueError("content must not be empty")
        cur = self.conn.execute(
            "INSERT INTO memories(scope, kind, content, importance, created) VALUES (?, ?, ?, ?, ?)",
            (scope, kind, content.strip(), float(importance), time.time()),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def search(self, scope: str, query: str, limit: int = 5) -> list[dict]:
        q = _bigrams(query)
        rows = self.conn.execute(
            "SELECT id, scope, kind, content, importance, created FROM memories WHERE scope = ? ORDER BY importance DESC, created DESC",
            (scope,),
        ).fetchall()
        scored = []
        for r in rows:
            content = r["content"]
            overlap = len(q & _bigrams(content)) if q else 0
            if not q or overlap:
                scored.append((overlap + r["importance"] * 0.1, dict(r)))
        scored.sort(key=lambda x: (-x[0], -x[1]["created"]))
        return [d for _, d in scored[:limit]]

    def forget(self, scope: str, keyword: str) -> int:
        cur = self.conn.execute(
            "DELETE FROM memories WHERE scope = ? AND content LIKE ?", (scope, f"%{keyword}%")
        )
        self.conn.commit()
        return cur.rowcount

    def stats(self, scope: str) -> dict:
        rows = self.conn.execute(
            "SELECT kind, COUNT(*) AS n FROM memories WHERE scope = ? GROUP BY kind", (scope,)
        ).fetchall()
        return {r["kind"]: r["n"] for r in rows}

    def close(self) -> None:
        self.conn.close()


def demo() -> None:
    with tempfile.TemporaryDirectory() as td:
        store = MemoryStore(Path(td) / "memory.db")
        store.add("owner:10001", "facts", "主人明天下午三点面试", importance=2.0)
        store.add("owner:10001", "episodes", "今天聊了面试准备", importance=1.0)
        store.add("owner:10002", "facts", "另一个主人的私事", importance=1.0)
        hits = store.search("owner:10001", "面试", limit=5)
        for h in hits:
            print(f"- {h['kind']}: {h['content']}")
        print("stats:", store.stats("owner:10001"))
        print("forgot:", store.forget("owner:10001", "面试准备"))
        store.close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="dafeiyu standalone memory store")
    sub = ap.add_subparsers(dest="cmd")
    addp = sub.add_parser("add")
    addp.add_argument("db")
    addp.add_argument("--scope", default="owner:1")
    addp.add_argument("--kind", default="facts", choices=sorted(KINDS))
    addp.add_argument("content")
    sp = sub.add_parser("search")
    sp.add_argument("db")
    sp.add_argument("query")
    sp.add_argument("--scope", default="owner:1")
    sub.add_parser("demo")
    args = ap.parse_args(argv)
    if args.cmd == "add":
        st = MemoryStore(args.db)
        print("id:", st.add(args.scope, args.kind, args.content))
        st.close()
    elif args.cmd == "search":
        st = MemoryStore(args.db)
        for r in st.search(args.scope, args.query):
            print(r["kind"], r["content"])
        st.close()
    else:
        demo()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
