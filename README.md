# nutrition

Track meals, calories, protein, carbs, and fat in a local SQLite diary. Log foods from the terminal or send structured meal data from a script or agent. Nutrition values come from the references you supply. The CLI works offline and calculates each portion and daily total.

## Install

The CLI requires Python 3.11 or newer. Clone the repository to get the source.

```sh
git clone https://github.com/SamFHarrison/nutrition.git
cd nutrition
```

If you're reviewing a pull request, check out its branch before installing. The checkout must contain `pyproject.toml`.

With [uv](https://docs.astral.sh/uv/getting-started/installation/), install the command into an isolated environment and put it on your PATH. The first install may download Python and the package's build tools.

```sh
uv tool install --managed-python --python 3.12 .
nutrition --version
nutrition --help
```

If uv reports that its tool directory is missing from your PATH, run `uv tool update-shell` and open a fresh terminal. You can also run `python -m pip install .` from an activated Python 3.11+ virtual environment.

## Try a meal

Use a temporary diary to try the commands with illustrative values. The four flags describe the whole portion you ate, in kcal and grams.

```sh
diary_dir="$(mktemp -d)"
diary="$diary_dir/nutrition.sqlite3"

nutrition log "Yoghurt" --db "$diary" \
  --calories 120 --protein 15 --carbs 9 --fat 3
nutrition totals --db "$diary"
nutrition list --db "$diary"
```

The diary now contains one meal with **120 kcal, 15 g protein, 9 g carbs, and 3 g fat**. Use the meal ID from `list` to inspect, correct, or remove the entry.

## Work with your diary

| Task | Command |
| --- | --- |
| See today's totals | `nutrition totals` |
| See a previous day | `nutrition totals --date yesterday` |
| See daily totals for a date range | `nutrition totals --from 2026-12-01 --to 2026-12-07` |
| Browse all active meals | `nutrition list --all` |
| Inspect a meal's portions and sources | `nutrition show MEAL_ID` |
| Fix the day a meal was eaten | `nutrition correct MEAL_ID --date yesterday` |
| Remove a meal from totals | `nutrition remove MEAL_ID` |
| Restore a removed meal | `nutrition restore MEAL_ID` |

Pass the same `--db "$diary"` to keep using the temporary diary. The first successful log creates the database. The CLI uses the macOS-style path `~/Library/Application Support/nutrition/nutrition.sqlite3` by default. Use `--db PATH` for another diary or set `NUTRITION_DB` to an absolute path for a different default.

The CLI reads the machine's default timezone from `/etc/localtime`. Use `--timezone` or `NUTRITION_TIMEZONE` with an IANA timezone such as `Europe/London` to override it for relative dates and new timed meals. The CLI has been tested on macOS.

## Use scripts or agents

Use JSON for a meal with multiple foods or values given per reference serving. The CLI scales each food to the portion eaten and preserves the original values, source, and any estimate notes. Save the [example meal](docs/reference.md#meal-input) as `meal.json` and set its `date` to `"today"` to add it to the day used in the quick start.

```sh
nutrition log --db "$diary" --input meal.json --request-id lunch-001 --json
nutrition totals --db "$diary" --json
nutrition list --db "$diary" --all --json > diary.json
```

Use `--input -` to pass JSON over stdin. If a log command might have succeeded before its response was lost, repeat it with the same request ID and meal data. The CLI returns the original receipt for that request.

The optional [track-nutrition skill](skills/track-nutrition/SKILL.md) guides agents through matching foods and portions, finding missing nutrition values, logging the meal, and reporting totals. Make it available using your agent's usual skill-loading mechanism. The agent needs access to the installed `nutrition` command and the diary you want it to use.

## Help and development

Run `nutrition <command> --help` for flags and examples. Run `nutrition reference` for the full Markdown manual for your installed version, including input and output schemas, dates, corrections, and exit statuses. The same [CLI reference](docs/reference.md) is available in the repository.

To run the CLI test suite, install the checkout into a Python 3.11+ virtual environment and run the following from the repository root with that environment active.

```sh
python -m pip install .
python -m unittest discover -s tests
```

The tests use temporary SQLite diaries.
