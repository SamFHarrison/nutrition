# nutrition

A local command-line diary for meals, calories, protein, carbs, and fat.

## Install from a checkout

With Python 3.11 or newer, run `python3 -m pip install .` in an activated virtual environment. The `nutrition` command is then available wherever that environment's executables are on your path.

```sh
nutrition log "Yoghurt" --calories 120 --protein 15 --carbs 9 --fat 3
nutrition totals
```

On macOS, the diary is stored at `~/Library/Application Support/nutrition/nutrition.sqlite3`. Use `--db PATH` for a separate test diary.

See the [CLI reference](docs/reference.md) for all commands, the [optional agent integration](docs/agent-integration.md) for the bundled skill, and the [release guide](docs/release.md) for the Homebrew tap.
