"""Offline spelling, arithmetic, reminders and local saved data."""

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
        # A notebook can contain names and even old typos. It is not a dictionary.
        self.personal = set(personal)

    def add(self, word):
        self.personal.add(word)

    def check(self, word):
        if self.checker.known([word]):
            return None
        self.checker.distance = 2 if len(word) <= 8 else 1
        ranked = self.checker.candidates(word) or set()
        return sorted(ranked, key=lambda item: (item not in self.personal, -self.checker[item], item))[:3]


def spelling_hint(word, target):
    """Describe a single edit, without guessing at the cause of a longer typo."""
    index = 0
    while index < min(len(word), len(target)) and word[index] == target[index]:
        index += 1
    a, b = word[index:], target[index:]
    if a and b and a[1:] == b[1:]:
        pos = "最后一个" if len(a) == 1 else f"第 {index + 1} 个"
        return f"{pos}字母是 {b[0]} 哦！"
    if len(a) >= 2 and a[1] + a[0] + a[2:] == b:
        return f"把 {a[:2]} 换个顺序，写成 {b[:2]}！"
    if a and a[1:] == b:
        return f"第 {index + 1} 个字母 {a[0]} 多写啦！"
    if b and b[1:] == a:
        return f"第 {index + 1} 个字母别漏了 {b[0]}！"
    return "再拼一遍试试吧！"


@dataclass(frozen=True)
class Problem:
    left: int
    right: int
    operator: int

    @classmethod
    def choose(cls, grade, rng):
        limit = 20 if grade <= 2 else 50 if grade <= 4 else 100
        operator = rng.randint(1, 2 if grade <= 2 else 4)
        if operator == 4:
            # Pick the factors first: every division has an exact integer answer.
            divisor = rng.randint(2, 9 if grade <= 4 else 12)
            quotient = rng.randint(2, 9 if grade <= 4 else 20)
            return cls(divisor * quotient, divisor, operator)
        if operator == 3:
            return cls(rng.randint(2, 9 if grade == 3 else limit), rng.randint(2, 9), operator)
        left = rng.randint(1, limit)
        return cls(left, rng.randint(1, left if grade <= 2 else limit), operator)

    @property
    def answer(self):
        left, right = self.left, self.right
        if self.operator == 4:
            return left // right
        return (left + right, left - right, left * right)[self.operator - 1]

    def explanation(self):
        left, right = self.left, self.right
        if self.operator == 4:
            return f"想想乘法，{right} × {self.answer} = {left}。"
        if self.operator == 3:
            if left < 10:
                return f"把 {left} 一共加 {right} 次，得到 {self.answer}。"
            tens, ones = divmod(left, 10)
            return f"分开乘，{tens * 10} × {right} 加 {ones} × {right} 就是 {self.answer}。"
        if right < 10:
            if self.operator == 1:
                return f"从 {left} 起往后数 {right} 个，得到 {self.answer}。"
            return f"从 {left} 起往前数 {right} 个，得到 {self.answer}。"
        tens, ones = divmod(right, 10)
        tens *= 10
        if self.operator == 1:
            return f"先加 {tens} 得 {left + tens}，再加 {ones} 得 {self.answer}。"
        return f"先减 {tens} 得 {left - tens}，再减 {ones} 得 {self.answer}。"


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


def _number(text):
    if text.isdigit():
        return int(text)
    digits = "零一二三四五六七八九"
    text = text.replace("两", "二").replace("〇", "零")
    if re.fullmatch("[一二三四五六七八九]?十[一二三四五六七八九]?", text):
        tens, _, ones = text.partition("十")
        return 10 * digits.index(tens or "一") + digits.index(ones or "零")
    if re.fullmatch("零?[零一二三四五六七八九]", text):
        return digits.index(text[-1])
    raise ValueError("没看懂数字，可以写成 17:30 哦。")


def reminder_time(text, now):
    """Resolve the original MMDDhhmm or a short Chinese time expression, to the minute."""
    text = re.sub(r"\s+", "", normalize(text)).replace("星期", "周")
    text = re.sub(r"^([今明后])([早晚])上?", r"\1天\2上", text)
    if re.fullmatch("[0-9]{8}", text):
        return next_occurrence(text, now)
    number = r"(?:[0-9]{1,2}|[零〇一二两三四五六七八九十]{1,3})"
    delay = re.fullmatch(rf"({number}|[0-9]{{3}})(分钟|小时)后", text)
    if delay:
        amount = _number(delay[1])
        if not amount:
            raise ValueError("要过多久提醒？试试 10分钟后。")
        due = now + timedelta(minutes=amount * (60 if delay[2] == "小时" else 1))
        if due.second or due.microsecond:
            due += timedelta(minutes=1)
        return due.replace(second=0, microsecond=0)

    match = re.fullmatch(
        rf"(今天|明天|后天|下?周[一二三四五六日天]|[0-9]{{1,2}}月[0-9]{{1,2}}日)?"
        rf"(凌晨|早上|上午|中午|下午|晚上)?({number})(?::([0-9]{{2}})|[点时](半|{number}分?)?)", text)
    if not match:
        raise ValueError("试试明天五点半，或输入 12051730。")
    day, period, hour, minute, spoken = match.groups()
    hour = _number(hour)
    minute = 30 if spoken == "半" else _number(minute or (spoken or "0").rstrip("分"))
    if period:
        if not 1 <= hour <= 12:
            raise ValueError("带早晚时，请用 1 到 12 点。")
        if period in ("下午", "晚上", "中午") and hour < 12:
            hour += 12
        elif period == "凌晨" and hour == 12:
            hour = 0
        elif period == "晚上" and hour == 12:
            raise ValueError("请用次日的 00:00 表示午夜。")
    if hour > 23 or minute > 59:
        raise ValueError("没有这个时刻，请重新输入。")
    if day and "月" in day:
        month, date = map(int, day[:-1].split("月"))
        return next_occurrence(f"{month:02}{date:02}{hour:02}{minute:02}", now)
    due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if day and "周" in day:
        offset = "一二三四五六日".index(day[-1].replace("天", "日")) - now.weekday()
        due += timedelta(days=offset + (7 if day.startswith("下") else 0))
        if due <= now:
            due += timedelta(days=7)
    elif day:
        due += timedelta(days=("今天", "明天", "后天").index(day))
        if due <= now:
            raise ValueError("今天这个时间已经过啦，换一个吧。")
    elif due <= now:
        due += timedelta(days=1)
    return due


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
