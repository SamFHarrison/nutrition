# Use nutrition with an agent

The repository includes an optional [track-nutrition skill](../skills/track-nutrition/SKILL.md). Make it available using your agent's skill-loading mechanism. The agent needs access to the installed `nutrition` command and the local diary you want it to use. It can use the same commands and database you use from a shell.

## Try a meal in a test diary

From the repository root, create a temporary diary and pass the [example meal](../examples/meal.json) over stdin. The example uses an illustrative food label.

```sh
test_dir="$(mktemp -d)"
test_db="$test_dir/diary.sqlite3"

nutrition log --db "$test_db" --input - --request-id example-lunch --json \
  < examples/meal.json
nutrition list --db "$test_db" --json
nutrition totals --db "$test_db" --json
```

The meal should contribute 195 kcal, 4.5 g protein, 42 g carbs, and 0.6 g fat. Use `nutrition show ID --db "$test_db" --json` with the ID from the log response to inspect its portions, source, and estimate note.

To check the handoff through an agent, give it the same absolute database path and ask it for today's totals. It should be able to retrieve the meal and return the same totals. See the [CLI reference](reference.md) for the JSON contract.
