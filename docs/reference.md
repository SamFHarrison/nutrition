# Nutrition CLI reference

`nutrition` records what you ate, calculates calories and macros from supplied nutrition values, and reports totals from a local SQLite database. Log meals directly from the shell or pass structured JSON from a script or agent. The CLI validates the inputs, performs the arithmetic, and reads and writes a local diary. It works offline and can be run from any directory.

The interface follows the Command Line Interface Guidelines for discoverable help, brief human-readable output, structured input and output, and recoverable mistakes. [Help](https://clig.dev/#help) · [Output](https://clig.dev/#output) · [Errors](https://clig.dev/#errors) · [Arguments and flags](https://clig.dev/#arguments-and-flags) · [Robustness](https://clig.dev/#robustness)

## Quick start

Log a food when you already know the macros for the portion you ate. The values below are illustrative.

```sh
nutrition log "Yoghurt" --calories 120 --protein 15 --carbs 9 --fat 3
nutrition totals
nutrition list --date yesterday
```

For a meal with multiple items or a source that gives values per 100 g, pass the portions and reference values in JSON.

```sh
nutrition log --input meal.json --request-id breakfast-001 --json
nutrition totals --date today --json
```

## Commands

| Command | Purpose |
| --- | --- |
| `nutrition`, `nutrition --help` | Show the command list and common examples. |
| `nutrition <command> --help` | Show usage, flags, defaults, and examples for a command. |
| `nutrition --version` | Print the installed CLI version. |
| `nutrition reference` | Print the installed CLI reference as Markdown. |
| `nutrition log` | Record a meal and return the revised daily total. |
| `nutrition list` | List meals for a day, date range, or the full history. |
| `nutrition show` | Inspect a meal, including portions, sources, and calculations. |
| `nutrition totals` | Report the four nutrient totals by day. |
| `nutrition correct` | Update a meal, with an option to check its revision. |
| `nutrition remove` | Exclude a meal from the diary and daily totals. |
| `nutrition restore` | Return a removed meal to the diary and daily totals. |

### `reference`

`nutrition reference` writes the full Markdown reference to stdout. It works offline from any directory and does not open the diary. Use `nutrition <command> --help` for a short guide to one command.

### Common options

| Option | Behaviour |
| --- | --- |
| `-h`, `--help` | Print help to stdout and exit successfully. |
| `--version` | Print the CLI version by itself to stdout. |
| `--json` | Select the JSON response contract for a data command. Input format is chosen separately. |
| `--db PATH` | Use a particular SQLite file for this invocation. An explicit relative path is relative to the current directory. |
| `--timezone ZONE` | Use an IANA timezone such as `Europe/London` to resolve relative dates and assign a day to timed entries for this invocation. |

Common data-command options may appear before or after the command name. Value-taking flags accept `--flag VALUE` and `--flag=VALUE`. Use `--` to end option parsing. Commands use their full names. Invalid arguments produce a diagnostic and point to the applicable help.

### `log`

```text
nutrition log NAME --calories KCAL --protein GRAMS --carbs GRAMS --fat GRAMS
              [--date DAY | --at TIMESTAMP] [--request-id KEY]
nutrition log --input FILE [--request-id KEY]
```

- The first form records one item named `NAME`. The four required numbers describe the whole portion eaten. The CLI records it as one serving with a manual source.
- The second form takes one [meal document](#meal-input) from a file or from stdin with `--input -`. Include timing in the document.
- `--request-id` is an optional caller-generated key scoped to the database. Reuse the same key and payload when retrying an uncertain write. Reusing a key with the same validated input returns the original receipt, including the original daily snapshot, with `replayed: true`. Reusing it with different input fails with `conflict`. Compare field values after validation and defaulting, independently of JSON formatting, and keep relative dates and omitted timing as supplied for that comparison. Two intentional identical meals use distinct keys. Use `show` for the current meal and `totals` for current totals.
- Success returns the saved meal, its day's totals after the write, and whether this was a replay. The meal, snapshot, and request receipt are recorded atomically.

### `list`

```text
nutrition list [--date DAY | --from DAY --to DAY | --all] [--include-removed]
```

Defaults to today. Prints one row per meal with its ID, day, label or item names, and nutrient totals. JSON returns full meal records, so `nutrition list --all --json > diary.json` exports the active diary with source details.

Rows are sorted by day descending, then by recorded time descending with date-only meals last, then by creation time descending and ID ascending. Add `--include-removed` to include removed meals, which are marked in the output. An empty selection succeeds with an empty list.

### `show`

```text
nutrition show ID
```

Shows one meal with its items, consumed and reference amounts, original and calculated values, sources, estimate notes, and meal total. Removed meals remain inspectable by ID and are marked as removed.

### `totals`

```text
nutrition totals [--date DAY | --from DAY --to DAY]
```

Defaults to today. A range returns one row per day in ascending date order. Every selected day appears, including days with zero entries. A row carries the four totals, the number of active meals, and the number of meals with one or more estimated items. Removed meals are excluded. Both range endpoints are required and inclusive.

### `correct`

```text
nutrition correct ID --input FILE [--if-revision N]
nutrition correct ID --date DAY [--if-revision N]
nutrition correct ID --at TIMESTAMP [--if-revision N]
```

The file or stdin contains one JSON object with at least one of the fields below. Omitted fields retain their existing values. The existing meal ID and creation time are preserved.

| Field | Effect |
| --- | --- |
| `label`, `description` | Replace the value. Use `null` to clear it. |
| `items` | Replace the entire item list with one or more complete input items. |
| `date`, `at` | Assign a new day or instant. These fields are mutually exclusive. Setting `date` clears the recorded consumption time. |

To fix a portion, use `show --json`, build an `items` array with the input fields and the revised amount, and pass the array in the correction object. Pass the revision from `show` as `--if-revision` to guard against concurrent changes. If another write has changed the meal in the meantime, re-read it before deciding whether to retry.

`--if-revision` takes a positive integer and is checked against the current record before a change or no-op can succeed. `remove` and `restore` use the same rule.

Success returns the revised meal and the updated totals for each affected day, in date order. A correction that leaves the record identical keeps its revision. A removed meal must be restored before it can be corrected.

### `remove` and `restore`

```text
nutrition remove ID [--if-revision N]
nutrition restore ID [--if-revision N]
```

Both commands operate on one meal. `remove` marks it removed and prints its ID, the revised day total, and the command to restore it. `restore` marks it active and prints the revised day total. Both return the meal and affected daily totals in JSON. They take effect without a prompt. Repeating the same operation on an already removed or restored meal succeeds without changing its revision, provided any supplied revision still matches. An unknown ID is an error.

## Meal input

`--input FILE` reads a single UTF-8 JSON object. Use `--input -` for a pipe or redirection. If stdin is a terminal, usage fails immediately with a short example. Unknown fields, duplicate JSON keys, and missing required values are input errors. Examples use illustrative nutrition values.

```json
{
  "label": "Lunch",
  "description": "150 g of rice from the label",
  "date": "2026-12-13",
  "items": [
    {
      "name": "Cooked rice",
      "amount": { "quantity": 150, "unit": "g" },
      "reference": {
        "amount": { "quantity": 100, "unit": "g" },
        "nutrients": { "calories_kcal": 130, "protein_g": 3, "carbs_g": 28, "fat_g": 0.4 }
      },
      "source": { "kind": "label", "name": "Rice package label" },
      "estimate_note": null
    }
  ]
}
```

- A meal requires a non-empty `items` array. `label` is an optional short title. `description` is optional free text about the meal. `date` and `at` are optional and mutually exclusive.
- An item requires `name`, `amount`, `reference`, and `source`. An amount has a positive `quantity` and a unit of `g`, `ml`, or `serving`. Consumed and reference amounts must use the same unit. For a half pouch with a reference per pouch, send `0.5 serving` against `1 serving`; for a per-100 g reference, supply grams consumed.
- `reference` requires an `amount` and `nutrients`. Nutrition values use the four keys shown above and must be non-negative JSON numbers. A missing value is an error. Explicit zero is valid. Calories come from the supplied value.
- `source.kind` is one of `web`, `label`, `manual`, or `estimate`. A web source requires an HTTP or HTTPS `url`. A label source requires a `name`. A manual source may include a `name`. An estimate source requires an `estimate_note`. Every source can include a `name` and a `url` when available. The CLI stores the source alongside the supplied reference values.
- `estimate_note` is an optional non-empty string or `null`. Use it whenever the food match or amount involves a material assumption, even when the reference comes from a label or website. A meal counts as estimated if any item has an estimate note.

### Calculation rules

For each item and nutrient, multiply the reference value by consumed quantity divided by reference quantity. Accept exact decimal inputs and round each calculated item value to three decimal places, with ties rounded upward. Sum those item values for meal and daily totals, using decimal arithmetic. JSON exposes those values as numbers. Terminal output may round for display.

The rice example yields `195` kcal, `4.5` g protein, `42` g carbs, and `0.6` g fat. The same calculation applies to manual entry, where both amounts are one serving.

## Dates and storage

- `DAY` accepts `YYYY-MM-DD`, `today`, or `yesterday`. Relative dates use the effective timezone and are resolved once per invocation. Query selectors take either one day or a range.
- `TIMESTAMP` is an RFC 3339 timestamp with an explicit UTC offset or `Z` and up to six fractional-second digits. If a meal has an instant, its diary date is derived using the effective timezone, and its instant is returned in UTC. If a meal has only a date, its consumption time is `null`. Omitting both records the current instant. The assigned diary date is stored, so changing timezone later does not regroup older meals.
- On macOS, the default database is `~/Library/Application Support/nutrition/nutrition.sqlite3`. Database precedence is `--db`, then `NUTRITION_DB`, then the default path. `NUTRITION_DB` takes an absolute path. Timezone precedence is `--timezone`, then `NUTRITION_TIMEZONE`, then the Mac's local timezone.
- The first successful `log` creates the database. It creates the parent directory for the default location. An override path must have an existing parent. With an absent default database, `list` returns an empty selection, `totals` returns zero totals, and commands that take a meal ID report that the meal was not found. An absent override database gives a storage error on commands other than `log`.
- Validation completes before a write is applied. Meal data, revision checks, and the returned daily snapshot use the same transaction. An interrupted operation may have committed before its response arrived. For logging, retry with the same request ID. For other writes, inspect the meal or retry a guarded write with the original revision and inspect on conflict.

## JSON responses

A successful data command with `--json` emits a single JSON object followed by a newline. Fields are stable within this contract version. Consumers should ignore additional response fields. Dates use `YYYY-MM-DD` and timestamps use RFC 3339 UTC. IDs are opaque strings, used in full as printed. A meal's integer revision starts at `1` and increases with each change to the record or its active status.

The top-level object contains `schema_version: 1` and the command's fields below.

| Command | Fields |
| --- | --- |
| `log` | `meal` (meal), `day` (daily summary), `replayed` (boolean). |
| `list` | `meals` (array of meals). |
| `show` | `meal` (meal). |
| `totals` | `days` (array of daily summaries). |
| `correct`, `remove`, `restore` | `meal` (meal), `days` (array of affected daily summaries). |

A **meal** contains `id`, `revision`, `date`, `at`, `label`, `description`, `created_at`, `updated_at`, `removed_at`, `items`, and `totals`. The fields `at`, `label`, `description`, and `removed_at` may be `null`. Each item contains the input fields plus `nutrients`, the calculated values for the consumed amount. Missing optional source fields are omitted. An unset estimate note is returned as `null`. A meal's `totals` and an item's `nutrients` have the same four numeric fields as a reference's `nutrients`.

A **daily summary** contains `date`, `meal_count`, `estimated_meal_count`, and `totals`. This response shows a day with only the rice meal.

```json
{
  "schema_version": 1,
  "days": [
    {
      "date": "2026-12-13",
      "meal_count": 1,
      "estimated_meal_count": 0,
      "totals": { "calories_kcal": 195, "protein_g": 4.5, "carbs_g": 42, "fat_g": 0.6 }
    }
  ]
}
```

Default output is brief text with labelled units. Piped output stays plain text unless `--json` is explicit. Help and version are plain text. Results go to stdout, diagnostics go to stderr, and data commands never prompt. Scripts can rely on JSON keys and exit status independently of how the terminal display evolves.

## Errors and exit status

| Exit | JSON code | Meaning |
| --- | --- | --- |
| `0` | | Success, including empty reads and help. |
| `1` | `storage_error`, `database_busy`, `internal_error` | The operation could not complete. Diagnostics identify the cause and suggest a recovery when possible. |
| `2` | `invalid_input` | Invalid command, flags, dates, or payload. |
| `3` | `not_found` | The requested meal ID does not exist. |
| `4` | `conflict` | The revision is stale, the meal's state blocks the requested change, or a request ID already belongs to different input. |
| `130` | `interrupted` | The command was interrupted with Ctrl-C. |

On failure, stdout is empty. With `--json`, stderr contains one error object. When applicable, `field` identifies the relevant flag or input path. Without `--json`, stderr contains a human-readable diagnostic and, where useful, an example or recovery action.

```json
{
  "schema_version": 1,
  "error": {
    "code": "invalid_input",
    "message": "Use the same unit for the consumed and reference amounts.",
    "field": "items[0].reference.amount.unit"
  }
}
```
