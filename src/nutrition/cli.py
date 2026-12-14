"""Entry point and terminal interface."""

import argparse
from datetime import UTC, datetime, timedelta
from importlib.metadata import version
from importlib.resources import files
from shlex import join
import sqlite3
import sys

from .diary import (
    correction, date_range, instant_text, manual_meal, resolve_timing, timezone_for, validated_meal,
)
from .errors import DiaryError, EXIT_STATUS, invalid
from .storage import change_meal, database_path, get_meal, list_meals, log_meal, open_diary, summaries
from .wire import dumps, read_document


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise invalid(None, f"{message.rstrip('.')}. Run '{self.prog} --help' for usage.")


def _common(parser):
    parser.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="return JSON")
    parser.add_argument("--db", metavar="PATH", default=argparse.SUPPRESS, help="use this SQLite diary")
    parser.add_argument("--timezone", metavar="ZONE", default=argparse.SUPPRESS, help="use this IANA timezone")


def _dates(parser):
    parser.add_argument("--date", metavar="DAY", help="select one day (default: today)")
    parser.add_argument("--from", dest="start", metavar="DAY", help="start of an inclusive date range")
    parser.add_argument("--to", dest="end", metavar="DAY", help="end of an inclusive date range")


def _parser():
    parser = Parser(
        prog="nutrition", description="Track meals and daily nutrition totals.",
        epilog='Examples: nutrition totals --date yesterday; nutrition log --input meal.json',
        allow_abbrev=False,
    )
    parser.add_argument("--version", action="version", version=version("nutrition-cli"), help="show the installed version")
    _common(parser)
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")
    log = commands.add_parser("log", help="record a meal", allow_abbrev=False)
    _common(log)
    log.add_argument("name", nargs="?", metavar="NAME", help="name of a single food")
    log.add_argument("--input", metavar="FILE", help="read a JSON meal (use - for stdin)")
    log.add_argument("--calories", metavar="KCAL", help="calories in the portion eaten")
    for nutrient in ("protein", "carbs", "fat"):
        log.add_argument(f"--{nutrient}", metavar="GRAMS", help=f"{nutrient} in the portion eaten")
    when = log.add_mutually_exclusive_group()
    when.add_argument("--date", metavar="DAY", help="record a day without a time")
    when.add_argument("--at", metavar="TIMESTAMP", help="record an RFC 3339 timestamp")
    log.add_argument("--request-id", metavar="KEY", help="reuse this key and input to retry a log")

    totals = commands.add_parser("totals", help="show daily calories and macros", allow_abbrev=False)
    _common(totals)
    _dates(totals)

    listing = commands.add_parser("list", help="list recorded meals", allow_abbrev=False)
    _common(listing)
    _dates(listing)
    listing.add_argument("--all", action="store_true", help="show the full history")
    listing.add_argument("--include-removed", action="store_true", help="include meals marked as removed")

    show = commands.add_parser("show", help="show a meal and its sources", allow_abbrev=False)
    _common(show)
    show.add_argument("id", metavar="ID", help="meal ID from nutrition list")

    for name, help_text in (
        ("correct", "correct a recorded meal"),
        ("remove", "remove a meal from daily totals"),
        ("restore", "restore a removed meal"),
    ):
        edit = commands.add_parser(name, help=help_text, allow_abbrev=False)
        _common(edit)
        edit.add_argument("id", metavar="ID", help="meal ID from nutrition list")
        edit.add_argument("--if-revision", type=int, metavar="N", help="require the revision from nutrition show")
        if name == "correct":
            change = edit.add_mutually_exclusive_group(required=True)
            change.add_argument("--input", metavar="FILE", help="read a JSON correction (use - for stdin)")
            change.add_argument("--date", metavar="DAY", help="assign a day without a time")
            change.add_argument("--at", metavar="TIMESTAMP", help="assign an RFC 3339 timestamp")
    commands.add_parser(
        "reference", help="print the installed CLI reference as Markdown",
        description="Print the full installed CLI reference as Markdown.",
        allow_abbrev=False,
    )
    return parser


def _log(args, path, default, today, now, zone):
    if args.input is None:
        document = manual_meal(args)
    else:
        if any(value is not None for value in (
            args.name, args.calories, args.protein, args.carbs, args.fat, args.date, args.at,
        )):
            raise invalid("--input", "Use --input by itself for meal data, or supply a name and nutrient flags.")
        document = read_document(args.input, sys.stdin)
    if args.request_id is not None and not args.request_id.strip():
        raise invalid("--request-id", "Supply a non-empty request ID.")
    validated = validated_meal(document, today)
    day, at = resolve_timing(validated, today, now, zone)
    with open_diary(path, default, write=True, create=True) as connection:
        return log_meal(connection, validated, day, at, instant_text(now), args.request_id)


def _run(args):
    zone = timezone_for(getattr(args, "timezone", None))
    now = datetime.now(UTC)
    today = now.astimezone(zone).date()
    path, default = database_path(getattr(args, "db", None))
    if args.command == "log":
        return _log(args, path, default, today, now, zone)
    if args.command == "show":
        with open_diary(path, default) as connection:
            return {"meal": get_meal(connection, args.id)}
    if args.command in ("correct", "remove", "restore"):
        if args.if_revision is not None and args.if_revision < 1:
            raise invalid("--if-revision", "Provide a positive revision number from nutrition show.")
        changes = {}
        if args.command == "correct":
            if args.input is not None:
                document = read_document(args.input, sys.stdin)
            else:
                document = {"date": args.date} if args.date is not None else {"at": args.at}
            changes = correction(document, today, now, zone)
        with open_diary(path, default, write=True) as connection:
            return change_meal(connection, args.id, args.command, changes, instant_text(now), args.if_revision)
    if args.command == "list" and args.all:
        if any(value is not None for value in (args.date, args.start, args.end)):
            raise invalid("--all", "Use --all or a date selection.")
        with open_diary(path, default) as connection:
            return {"meals": list_meals(connection, None, args.include_removed)}
    start, end = date_range(args, today)
    with open_diary(path, default) as connection:
        if args.command == "list":
            return {"meals": list_meals(connection, (start.isoformat(), end.isoformat()), args.include_removed)}
        dates = [(start + timedelta(days=offset)).isoformat() for offset in range((end - start).days + 1)]
        return {"days": summaries(connection, dates)}


def _nutrients(values):
    return (
        f"{values['calories_kcal']:.3f} kcal, {values['protein_g']:.3f} g protein, "
        f"{values['carbs_g']:.3f} g carbs, {values['fat_g']:.3f} g fat"
    )


def _day_line(day):
    return (
        f"{day['date']}  {_nutrients(day['totals'])} "
        f"({day['meal_count']} meals, {day['estimated_meal_count']} estimated)"
    )


def _meal_line(meal):
    name = meal["label"] or ", ".join(item["name"] for item in meal["items"])
    marks = []
    if meal["removed_at"]:
        marks.append("removed")
    if any(item["estimate_note"] for item in meal["items"]):
        marks.append("estimated")
    state = f" ({', '.join(marks)})" if marks else ""
    return f"{meal['date']}  {meal['id']}  {name}{state}  {_nutrients(meal['totals'])}"


def _show(meal):
    print(_meal_line(meal))
    print(f"Revision {meal['revision']}")
    if meal["at"]:
        print(f"Eaten at {meal['at']}")
    if meal["description"]:
        print(f"Description: {meal['description']}")
    for item in meal["items"]:
        amount = item["amount"]
        reference = item["reference"]
        basis = reference["amount"]
        source = item["source"]
        provenance = " · ".join(source[key] for key in ("kind", "name", "url") if key in source)
        print(f"  {item['name']} ({amount['quantity']} {amount['unit']})  {_nutrients(item['nutrients'])}")
        print(f"    Reference per {basis['quantity']} {basis['unit']}: {_nutrients(reference['nutrients'])}")
        print(f"    Source: {provenance}")
        if item["estimate_note"]:
            print(f"    Estimate: {item['estimate_note']}")


def _display(args, result):
    if getattr(args, "json", False):
        print(dumps({"schema_version": 1} | result))
    elif args.command == "log":
        action = "Already logged" if result["replayed"] else "Logged"
        print(f"{action} meal {result['meal']['id']}.")
        print(_day_line(result["day"]))
    elif args.command == "show":
        _show(result["meal"])
    elif args.command == "list":
        if not result["meals"]:
            print("No meals found.")
        for meal in result["meals"]:
            print(_meal_line(meal))
    elif args.command in ("correct", "remove", "restore"):
        action = {"correct": "Corrected", "remove": "Removed", "restore": "Restored"}[args.command]
        meal = result["meal"]
        print(f"{action} meal {meal['id']} (revision {meal['revision']}).")
        for day in result["days"]:
            print(_day_line(day))
        if args.command == "remove":
            restore = ["nutrition", "restore", meal["id"]]
            if hasattr(args, "db"):
                restore.extend(("--db", args.db))
            print(f"To restore: {join(restore)}")
    else:
        for day in result["days"]:
            print(_day_line(day))


def _report(error, json_mode):
    if json_mode:
        detail = {"code": error.code, "message": str(error)}
        if error.field is not None:
            detail["field"] = error.field
        print(dumps({"schema_version": 1, "error": detail}), file=sys.stderr)
    else:
        field = f" ({error.field})" if error.field else ""
        print(f"nutrition{field}: {error}", file=sys.stderr)
    return EXIT_STATUS[error.code]


def main():
    argv = sys.argv[1:]
    prefix = argv[:argv.index("--")] if "--" in argv else argv
    json_mode = "--json" in prefix
    try:
        parser = _parser()
        args = parser.parse_args(argv)
        if args.command is None:
            if argv:
                parser.error("specify a command")
            parser.print_help()
            return 0
        if args.command == "reference":
            sys.stdout.write(files("nutrition._docs").joinpath("reference.md").read_text(encoding="utf-8"))
            return 0
        _display(args, _run(args))
    except DiaryError as error:
        return _report(error, json_mode)
    except KeyboardInterrupt:
        return _report(DiaryError("interrupted", "Interrupted. Check the diary before retrying a write."), json_mode)
    except sqlite3.Error as error:
        code = getattr(error, "sqlite_errorcode", 0) & 255
        if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            return _report(DiaryError("database_busy", "The diary is busy. Try again shortly."), json_mode)
        return _report(DiaryError("storage_error", f"Cannot access the diary: {error}. Check --db and file permissions."), json_mode)
    except OSError as error:
        return _report(DiaryError("storage_error", f"Cannot access a required file: {error}."), json_mode)
    except Exception:
        return _report(DiaryError("internal_error", "An unexpected error occurred. Report it with the command and CLI version."), json_mode)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
