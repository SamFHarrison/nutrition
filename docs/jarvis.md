# Track nutrition with Jarvis in Rex

Install `nutrition` on the Mac that hosts your Rex session. Copy the [track-nutrition skill](../integrations/jarvis/track-nutrition/) into `.agents/skills/track-nutrition/` in your Jarvis project. In a Rex pane on the Mac, launch `codex --search` from that project. Open the same pane in Rex on iPhone.

## Verify the handoff

1. From a Mac shell, run `mktemp -d` and copy the returned absolute path. Append `/diary.sqlite3` to that path and use it as the test database.
2. From iPhone, ask Jarvis to use the nutrition skill with that explicit database. As a reproducible example, ask it to log 150 g of cooked rice, with an illustrative label supplying 130 kcal, 3 g protein, 28 g carbs, and 0.4 g fat per 100 g. Tell it the portion size is estimated. For a separate live-search check, give it a product and portion whose nutrition values it must look up.
3. Check that Jarvis reports the entry ID and the example totals of 195 kcal, 4.5 g protein, 42 g carbs, and 0.6 g fat.
4. Open a fresh Mac shell and run the commands below with the same path and the returned ID. Verify the entry, estimate note, and daily totals.

```sh
nutrition list --db "$test_db" --json
nutrition show "$meal_id" --db "$test_db" --json
nutrition totals --db "$test_db" --json
```

The [example payload](../integrations/jarvis/meal.example.json) exercises the same handoff directly through stdin.

```sh
nutrition log --db "$test_db" --input - --request-id example-lunch --json \
  < integrations/jarvis/meal.example.json
```
