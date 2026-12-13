"""SQLite diary and transaction boundaries."""

from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
from uuid import uuid4

from .diary import calculate, combine
from .errors import DiaryError, invalid
from .wire import dumps, loads


_SCHEMA = (
    """CREATE TABLE meals (
        id TEXT PRIMARY KEY,
        diary_date TEXT NOT NULL,
        record TEXT NOT NULL
    )""",
    "CREATE INDEX meals_by_date ON meals(diary_date)",
    """CREATE TABLE receipts (
        request_id TEXT PRIMARY KEY,
        input TEXT NOT NULL,
        receipt TEXT NOT NULL
    )""",
)


def database_path(option):
    if option is not None:
        if not option:
            raise invalid("--db", "Provide a path to the SQLite database.")
        return Path(option).absolute(), False
    configured = os.environ.get("NUTRITION_DB")
    if configured is not None:
        path = Path(configured)
        if not path.is_absolute():
            raise invalid("NUTRITION_DB", "Set NUTRITION_DB to an absolute database path.")
        return path, False
    return Path.home() / "Library/Application Support/nutrition/nutrition.sqlite3", True


def _check_schema(connection, allow_create):
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version == 1:
        return
    if (
        allow_create and version == 0
        and connection.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone() is None
    ):
        for statement in _SCHEMA:
            connection.execute(statement)
        connection.execute("PRAGMA user_version = 1")
        return
    raise DiaryError("storage_error", "This file is not a supported nutrition database. Check --db.")


@contextmanager
def open_diary(path, default, *, write=False, create=False):
    if not path.exists() and not create:
        if default:
            yield None
            return
        raise DiaryError("storage_error", f"No diary at {path}. Check --db or run nutrition log to create it.")
    if create and default:
        path.parent.mkdir(parents=True, exist_ok=True)

    mode = "rwc" if create else ("rw" if write else "ro")
    connection = sqlite3.connect(f"{path.as_uri()}?mode={mode}", uri=True, isolation_level=None, timeout=3)
    try:
        connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        _check_schema(connection, create)
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def _day_meals(connection, start, end):
    if connection is None:
        return
    query = "SELECT record FROM meals WHERE diary_date BETWEEN ? AND ?"
    for (record,) in connection.execute(query, (start, end)):
        yield loads(record)


def list_meals(connection, dates, include_removed):
    if connection is None:
        return []
    if dates is None:
        rows = connection.execute("SELECT record FROM meals")
        records = (loads(record) for (record,) in rows)
    else:
        records = _day_meals(connection, *dates)
    meals = sorted(
        (meal for meal in records if include_removed or meal["removed_at"] is None),
        key=lambda meal: meal["id"],
    )
    return sorted(
        meals, key=lambda meal: (meal["date"], meal["at"] or "", meal["created_at"]), reverse=True,
    )


def get_meal(connection, meal_id):
    if connection is not None:
        row = connection.execute("SELECT record FROM meals WHERE id = ?", (meal_id,)).fetchone()
        if row is not None:
            return loads(row[0])
    raise DiaryError("not_found", f"No meal with ID {meal_id!r}. Use nutrition list to find an ID.", "id")


def summaries(connection, dates):
    meals_by_date = {day: [] for day in dates}
    for meal in _day_meals(connection, min(dates), max(dates)):
        if meal["date"] in meals_by_date and meal["removed_at"] is None:
            meals_by_date[meal["date"]].append(meal)
    return [{
        "date": day,
        "meal_count": len(meals),
        "estimated_meal_count": sum(
            any(item["estimate_note"] is not None for item in meal["items"]) for meal in meals
        ),
        "totals": combine(meal["totals"] for meal in meals),
    } for day, meals in meals_by_date.items()]


def log_meal(connection, document, day, at, now, request_id):
    if request_id is not None:
        previous = connection.execute(
            "SELECT input, receipt FROM receipts WHERE request_id = ?", (request_id,)
        ).fetchone()
        if previous is not None:
            stored_input, receipt = previous
            if loads(stored_input) != document:
                raise DiaryError("conflict", "This request ID was already used with different meal input.", "--request-id")
            return loads(receipt) | {"replayed": True}

    items = [calculate(item) for item in document["items"]]
    meal = {
        "id": uuid4().hex, "revision": 1, "date": day, "at": at,
        "label": document["label"], "description": document["description"],
        "created_at": now, "updated_at": now, "removed_at": None,
        "items": items, "totals": combine(item["nutrients"] for item in items),
    }
    connection.execute(
        "INSERT INTO meals (id, diary_date, record) VALUES (?, ?, ?)",
        (meal["id"], day, dumps(meal)),
    )
    receipt = {"meal": meal, "day": summaries(connection, [day])[0], "replayed": False}
    if request_id is not None:
        connection.execute(
            "INSERT INTO receipts (request_id, input, receipt) VALUES (?, ?, ?)",
            (request_id, dumps(document), dumps(receipt)),
        )
    return receipt


def change_meal(connection, meal_id, operation, changes, now, revision):
    original = get_meal(connection, meal_id)
    if revision is not None and revision != original["revision"]:
        raise DiaryError("conflict", "The meal revision changed. Run nutrition show and review it again.", "--if-revision")
    if operation == "correct" and original["removed_at"] is not None:
        raise DiaryError("conflict", "Restore this meal before correcting it.", "id")
    if operation == "remove":
        changes = {"removed_at": original["removed_at"] or now}
    elif operation == "restore":
        changes = {"removed_at": None}
    meal = original | changes
    if meal != original:
        meal["revision"] += 1
        meal["updated_at"] = now
        connection.execute(
            "UPDATE meals SET diary_date = ?, record = ? WHERE id = ?",
            (meal["date"], dumps(meal), meal_id),
        )
    return {"meal": meal, "days": summaries(connection, sorted({original["date"], meal["date"]}))}
