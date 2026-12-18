"""Offline spelling, arithmetic and local saved data."""

import calendar
import os
import re
import sqlite3
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path


WORD = re.compile(r"[a-z]+(?:['-][a-z]+)*")


def normalize(value):
    return unicodedata.normalize("NFKC", value).strip()


class Spelling:
    def __init__(self, personal):
        from spellchecker import SpellChecker

        self.checker = SpellChecker(language="en")
        self.checker.word_frequency.load_words(personal)

    def add(self, word):
        self.checker.word_frequency.load_words([word])

    def check(self, word):
        if self.checker.known([word]):
            return None
        self.checker.distance = 2 if len(word) <= 8 else 1
        ranked = self.checker.candidates(word) or set()
        return sorted(ranked, key=lambda item: (-self.checker[item], item))[:3]


@dataclass(frozen=True)
class Problem:
    left: int
    right: int
    operator: int

    @classmethod
    def choose(cls, grade, rng):
        limit = 20 if grade <= 2 else 50 if grade <= 4 else 100
        left = rng.randint(1, limit)
        return cls(left, rng.randint(1, left if grade <= 2 else limit),
                   rng.randint(1, 2 if grade <= 2 else 3))

    @property
    def answer(self):
        left, right = self.left, self.right
        return (left + right, left - right, left * right)[self.operator - 1]

    def explanation(self):
        left, right = self.left, self.right
        if right < 10:
            if self.operator == 1:
                return f"从 {left} 起往后数 {right} 个，得到 {self.answer}。"
            if self.operator == 2:
                return f"从 {left} 起往前数 {right} 个，得到 {self.answer}。"
            return f"把 {left} 一共加 {right} 次，得到 {self.answer}。"
        tens, ones = divmod(right, 10)
        tens *= 10
        if self.operator == 1:
            return f"先加 {tens} 得 {left + tens}，再加 {ones} 得 {self.answer}。"
        if self.operator == 2:
            return f"先减 {tens} 得 {left - tens}，再减 {ones} 得 {self.answer}。"
        return f"把 {right} 拆成 {tens} 和 {ones}。{left * tens} 加 {left * ones} 得 {self.answer}。"


@dataclass(frozen=True)
class Memo:
    id: int
    name: str
    code: str
    yearly: bool
    due: datetime
    state: str


def next_occurrence(code, after):
    if not re.fullmatch(r"[0-9]{8}", code):
        raise ValueError("请输入 8 位数字，例如 12051730。")
    month, day, hour, minute = (int(code[i:i + 2]) for i in range(0, 8, 2))
    try:
        datetime(2000, month, day, hour, minute)
    except ValueError:
        raise ValueError("没有这个日期或时刻，请重新输入。") from None
    for year in range(after.year, min(after.year + 9, 10000)):
        if month == 2 and day == 29 and not calendar.isleap(year):
            continue
        due = datetime(year, month, day, hour, minute)
        if due > after:
            return due
    raise ValueError("找不到可用的提醒日期。")


def data_path():
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share")
    return base / "AI小助手" / "2.0" / "助手.sqlite3"


def stamp(value):
    return value.isoformat(timespec="seconds")


class Store:
    def __init__(self, path=None):
        path = Path(path) if path is not None else data_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        with self.db:
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS words (word TEXT PRIMARY KEY);
                CREATE TABLE IF NOT EXISTS memos (
                    id INTEGER PRIMARY KEY, name TEXT NOT NULL, code TEXT NOT NULL,
                    yearly INTEGER NOT NULL, due TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending'
                );
                CREATE INDEX IF NOT EXISTS memos_due ON memos (state, due);
                CREATE TABLE IF NOT EXISTS places (name TEXT PRIMARY KEY);
                CREATE TABLE IF NOT EXISTS challenges (
                    obstacle TEXT NOT NULL, solution TEXT NOT NULL, PRIMARY KEY (obstacle, solution)
                );
            """)

    def close(self):
        self.db.close()

    def get(self, key, default):
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row[0] if row else default

    def settings(self, **settings):
        with self.db:
            self.db.executemany("INSERT OR REPLACE INTO settings VALUES (?, ?)", settings.items())

    def words(self):
        entries = self.db.execute("SELECT word FROM words ORDER BY rowid")
        return list(dict.fromkeys(["hello", "apple", *(word for word, in entries)]))

    def add_word(self, word):
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO words VALUES (?)", (word,))

    def places(self):
        return [name for name, in self.db.execute("SELECT name FROM places ORDER BY rowid")]

    def add_place(self, place):
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO places VALUES (?)", (place,))

    def challenges(self):
        return list(self.db.execute("SELECT obstacle, solution FROM challenges ORDER BY rowid"))

    def add_challenge(self, obstacle, solution):
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO challenges VALUES (?, ?)", (obstacle, solution))

    def remove_place(self, place):
        with self.db:
            self.db.execute("DELETE FROM places WHERE name=?", (place,))

    def remove_challenge(self, obstacle, solution):
        with self.db:
            self.db.execute("DELETE FROM challenges WHERE obstacle=? AND solution=?", (obstacle, solution))

    def memos(self):
        rows = self.db.execute("SELECT * FROM memos ORDER BY state != 'pending', due, id")
        return [Memo(id_, name, code, bool(yearly), datetime.fromisoformat(due), state)
                for id_, name, code, yearly, due, state in rows]

    def save_memo(self, name, code, yearly, now, original=None):
        if (original and original.state == "pending" and original.due > now
                and code == original.code):
            due = original.due
        else:
            due = next_occurrence(code, now)
        values = name, code, int(yearly), stamp(due)
        with self.db:
            if original is None:
                self.db.execute("INSERT INTO memos (name, code, yearly, due) VALUES (?, ?, ?, ?)", values)
            else:
                self.db.execute("UPDATE memos SET name=?, code=?, yearly=?, due=?, state='pending' WHERE id=?",
                                (*values, original.id))
        return due

    def remove_memo(self, id_):
        with self.db:
            self.db.execute("DELETE FROM memos WHERE id=?", (id_,))

    def collect_due(self, now, limit=None):
        since = now - timedelta(hours=24)
        delivered = []
        with self.db:
            rows = self.db.execute("""
                SELECT id, name, code, yearly, due FROM memos
                WHERE state='pending' AND due<=? ORDER BY due, id
            """, (stamp(now),)).fetchall()
            for id_, name, code, yearly, due in rows:
                recent = datetime.fromisoformat(due) >= since
                if yearly:
                    occurrence = next_occurrence(code, since - timedelta(seconds=1))
                    recent = occurrence <= now
                    new_due, state = stamp(next_occurrence(code, now)), "pending"
                else:
                    new_due, state = due, "delivered" if recent else "expired"
                updated = self.db.execute("""
                    UPDATE memos SET due=?, state=? WHERE id=? AND due=? AND state='pending'
                """, (new_due, state, id_, due))
                if updated.rowcount and recent:
                    delivered.append(name)
                    if len(delivered) == limit:
                        break
        return delivered
