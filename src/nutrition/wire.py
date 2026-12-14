"""JSON at the CLI and database boundaries."""

from decimal import Decimal
import json
from pathlib import Path

from .errors import invalid


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise invalid(None, f"Duplicate JSON key {key!r}.")
        result[key] = value
    return result


def _nonfinite(value):
    raise invalid(None, f"{value} is not a valid JSON number.")


def read_document(path, stdin):
    if path == "-" and stdin.isatty():
        raise invalid("--input", "Provide JSON with --input meal.json or redirect a file into --input -.")
    try:
        text = stdin.buffer.read().decode("utf-8") if path == "-" else Path(path).read_text(encoding="utf-8")
        return json.loads(
            text, parse_float=Decimal, parse_int=Decimal,
            parse_constant=_nonfinite, object_pairs_hook=_unique_object,
        )
    except (OSError, UnicodeError, ArithmeticError, ValueError, RecursionError) as error:
        raise invalid("--input", f"Cannot read one UTF-8 JSON document from {path!r}: {error}.") from error


def loads(text):
    return json.loads(text, parse_float=Decimal)


def dumps(value):
    """Keep exact Decimal values as JSON numbers."""
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return "{" + ", ".join(f"{json.dumps(key)}: {dumps(item)}" for key, item in value.items()) + "}"
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(dumps(item) for item in value) + "]"
    return json.dumps(value, allow_nan=False)
