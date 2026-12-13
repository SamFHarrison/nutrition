"""Entry point for the nutrition command."""

import argparse
from importlib.metadata import version


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="nutrition",
        description="Track meals and daily nutrition totals.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--version",
        action="version",
        version=version("nutrition-cli"),
        help="show the installed version and exit",
    )

    _, remaining = parser.parse_known_args()
    if remaining:
        argument = remaining[0]
        kind = "option" if argument.startswith("-") else "command"
        parser.error(f"unknown {kind} {argument!r}. Run 'nutrition --help' for usage.")

    parser.print_help()
    return 0
