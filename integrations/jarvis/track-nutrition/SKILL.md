---
name: track-nutrition
description: Research nutrition values and use the installed nutrition CLI to log meals or report saved calories, protein, carbs, and fat. Use for requests about the user's nutrition diary or when the user asks to record food.
---

# Track nutrition

Use the installed `nutrition` command. The diary lives on the machine running the command. Preserve its configured database and timezone, or use the options the user supplies for this task.

## Log a meal

1. Match each item to the food and amount eaten. Prefer a provided label or an authoritative source that matches the product and preparation. Use live search when reference values are missing. Keep the serving basis from the source, and use the same unit for the amount eaten. Ask one focused question if an unknown amount or product materially changes the result. Record an `estimate_note` for any material assumption used.
2. Build one JSON meal using the [meal input contract](https://github.com/SamFHarrison/nutrition/blob/main/docs/reference.md#meal-input). Each item needs its name, consumed amount, reference amount, four reference nutrient values, and source. Use a date or timestamp if the user gives one. Pass source URLs for web matches. The CLI performs all scaling and addition.
3. Send that JSON to `nutrition log --input - --request-id KEY --json`. Generate one unique key per intended meal. If the response is lost, retry with the same key and input. Use a distinct key for another meal even if the foods are identical. If the CLI returns a conflict, inspect the existing entry before any further write.
4. Confirm using the returned meal ID and daily totals. Mention any estimates that affect the result. For a replay, query `nutrition totals --date DAY --json` if current totals are needed because the receipt contains the original snapshot.

## Read or correct the diary

Use `nutrition totals --json` for today's saved totals, `nutrition list --json` to find a meal ID, and `nutrition show ID --json` to inspect portions and sources. Reading totals requires no web lookup.

For a requested correction, inspect the record first and pass its revision with `nutrition correct ID --input - --if-revision N --json`. A replacement item array includes all input items for that meal. Keep the existing sources and reference values unless the correction changes them.
