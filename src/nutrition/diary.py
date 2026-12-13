"""Meal validation, date selection, and nutrient arithmetic."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import os
from pathlib import Path
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .errors import invalid


NUTRIENTS = ("calories_kcal", "protein_g", "carbs_g", "fat_g")
DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:[Zz]|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


def timezone_for(option):
    configured = option if option is not None else os.environ.get("NUTRITION_TIMEZONE")
    if configured is None:
        with Path("/etc/localtime").open("rb") as zone_file:
            return ZoneInfo.from_file(zone_file)
    try:
        return ZoneInfo(configured)
    except (ValueError, ZoneInfoNotFoundError) as error:
        raise invalid("--timezone", f"Unknown IANA timezone {configured!r}.") from error


def instant_text(value):
    return value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def read_day(value, today, field):
    if value == "today":
        return today
    if value == "yesterday":
        return today - timedelta(days=1)
    if isinstance(value, str) and DAY.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise invalid(field, "Use a valid YYYY-MM-DD date, today, or yesterday.")


def read_instant(value, field):
    if isinstance(value, str) and TIMESTAMP.fullmatch(value):
        try:
            return datetime.fromisoformat(value.upper()).astimezone(UTC)
        except (ValueError, OverflowError):
            pass
    raise invalid(field, "Use an RFC 3339 timestamp with an explicit offset and at most six fractional digits.")


def date_range(args, today):
    if args.date is not None and (args.start is not None or args.end is not None):
        raise invalid("--date", "Use --date or the pair --from and --to.")
    if args.start is None and args.end is None:
        day = read_day(args.date if args.date is not None else "today", today, "--date")
        return day, day
    if args.start is None or args.end is None:
        raise invalid("--from" if args.start is None else "--to", "Supply both --from and --to.")
    start = read_day(args.start, today, "--from")
    end = read_day(args.end, today, "--to")
    if end < start:
        raise invalid("--to", "The end date must be on or after the start date.")
    return start, end


def _object(value, field, required=(), optional=()):
    if not isinstance(value, dict):
        raise invalid(field, "Expected a JSON object.")
    for key in value:
        if key not in required and key not in optional:
            raise invalid(f"{field}.{key}" if field else key, "Unknown field.")
    for key in required:
        if key not in value:
            raise invalid(f"{field}.{key}" if field else key, "This field is required.")
    return value


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise invalid(field, "Enter a non-empty string.")
    if any(0xD800 <= ord(character) <= 0xDFFF for character in value):
        raise invalid(field, "Enter valid Unicode text.")
    return value


def _number(value, field, *, positive=False):
    if not isinstance(value, Decimal) or not value.is_finite() or value < 0 or (positive and value == 0):
        requirement = "positive" if positive else "non-negative"
        raise invalid(field, f"Enter a {requirement} number.")
    return value


def _amount(value, field):
    _object(value, field, ("quantity", "unit"))
    quantity = _number(value["quantity"], f"{field}.quantity", positive=True)
    if value["unit"] not in ("g", "ml", "serving"):
        raise invalid(f"{field}.unit", "Choose g, ml, or serving.")
    return {"quantity": quantity, "unit": value["unit"]}


def _source(value, field):
    _object(value, field, ("kind",), ("name", "url"))
    kind = value["kind"]
    if kind not in ("web", "label", "manual", "estimate"):
        raise invalid(f"{field}.kind", "Choose web, label, manual, or estimate.")
    result = {"kind": kind}
    if "name" in value or kind == "label":
        result["name"] = _text(value.get("name"), f"{field}.name")
    if "url" in value or kind == "web":
        url = _text(value.get("url"), f"{field}.url")
        try:
            parsed = urlsplit(url)
            if parsed.scheme in ("http", "https") and parsed.hostname and not any(c.isspace() for c in url):
                result["url"] = url
                return result
        except ValueError:
            pass
        raise invalid(f"{field}.url", "Use an HTTP or HTTPS URL with a host.")
    return result


def _item(value, field):
    _object(value, field, ("name", "amount", "reference", "source"), ("estimate_note",))
    name = _text(value["name"], f"{field}.name")
    amount = _amount(value["amount"], f"{field}.amount")
    reference = _object(value["reference"], f"{field}.reference", ("amount", "nutrients"))
    basis = _amount(reference["amount"], f"{field}.reference.amount")
    if amount["unit"] != basis["unit"]:
        raise invalid(f"{field}.reference.amount.unit", "Use the same unit for the consumed and reference amounts.")
    nutrients_field = f"{field}.reference.nutrients"
    nutrients = _object(reference["nutrients"], nutrients_field, NUTRIENTS)
    source = _source(value["source"], f"{field}.source")
    note = value.get("estimate_note")
    if note is not None or source["kind"] == "estimate":
        note = _text(note, f"{field}.estimate_note")
    return {
        "name": name, "amount": amount,
        "reference": {
            "amount": basis,
            "nutrients": {key: _number(nutrients[key], f"{nutrients_field}.{key}") for key in NUTRIENTS},
        },
        "source": source, "estimate_note": note,
    }


def _timing(document, today):
    if "date" in document and "at" in document:
        raise invalid("at", "Use either date or at.")
    if "date" in document:
        read_day(document["date"], today, "date")
        return {"date": document["date"]}
    if "at" in document:
        return {"at": instant_text(read_instant(document["at"], "at"))}
    return {}


def _items(items):
    if not isinstance(items, list) or not items:
        raise invalid("items", "Provide at least one item.")
    return [_item(value, f"items[{index}]") for index, value in enumerate(items)]


def validated_meal(document, today):
    _object(document, None, ("items",), ("label", "description", "date", "at"))
    result = {
        key: _text(document[key], key) if document.get(key) is not None else None
        for key in ("label", "description")
    }
    result["items"] = _items(document["items"])
    return result | _timing(document, today)


def correction(document, today, now, zone):
    _object(document, None, optional=("items", "label", "description", "date", "at"))
    if not document:
        raise invalid("--input", "Provide at least one correction field.")
    result = {}
    for key in ("label", "description"):
        if key in document:
            result[key] = None if document[key] is None else _text(document[key], key)
    if "items" in document:
        result["items"] = [calculate(item) for item in _items(document["items"])]
        result["totals"] = combine(item["nutrients"] for item in result["items"])
    when = _timing(document, today)
    if when:
        result["date"], result["at"] = resolve_timing(when, today, now, zone)
    return result


def manual_meal(args):
    flags = dict(zip(NUTRIENTS, ("calories", "protein", "carbs", "fat"), strict=True))
    if args.name is None:
        raise invalid("name", "Provide a food name and four nutrient flags, or use --input.")
    nutrients = {}
    for key, option in flags.items():
        value = getattr(args, option)
        if value is None:
            raise invalid(f"--{option}", f"Supply --{option} for the consumed portion.")
        try:
            number = Decimal(value)
        except InvalidOperation as error:
            raise invalid(f"--{option}", "Enter a non-negative number.") from error
        nutrients[key] = _number(number, f"--{option}")
    amount = {"quantity": Decimal(1), "unit": "serving"}
    meal = {"items": [{
        "name": args.name, "amount": amount,
        "reference": {"amount": amount, "nutrients": nutrients},
        "source": {"kind": "manual"},
    }]}
    if args.date is not None:
        meal["date"] = args.date
    if args.at is not None:
        meal["at"] = args.at
    return meal


def resolve_timing(document, today, now, zone):
    if "date" in document:
        return read_day(document["date"], today, "date").isoformat(), None
    instant = read_instant(document["at"], "at") if "at" in document else now
    try:
        return instant.astimezone(zone).date().isoformat(), instant_text(instant)
    except (ValueError, OverflowError) as error:
        raise invalid("at", "The timestamp is outside the diary timezone's supported date range.") from error


def _from_thousandths(count):
    whole, fractional = divmod(count, 1000)
    return Decimal(f"{whole}.{fractional:03d}")


def calculate(item):
    reference = item["reference"]
    ratio = Fraction(item["amount"]["quantity"]) / Fraction(reference["amount"]["quantity"])
    nutrients = {}
    for key, value in reference["nutrients"].items():
        scaled = Fraction(value) * ratio * 1000
        rounded = (2 * scaled.numerator + scaled.denominator) // (2 * scaled.denominator)
        nutrients[key] = _from_thousandths(rounded)
    return item | {"nutrients": nutrients}


def combine(nutrients):
    thousandths = dict.fromkeys(NUTRIENTS, 0)
    for values in nutrients:
        for key in NUTRIENTS:
            thousandths[key] += int(Fraction(values[key]) * 1000)
    return {key: _from_thousandths(value) for key, value in thousandths.items()}
