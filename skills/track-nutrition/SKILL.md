---
name: track-nutrition
description: "Track what a user ate or drank, research missing nutrition values, save the meal, and report today's running calories, protein, carbs, and fat."
---

# Track nutrition

1. Identify what the user ate or drank and how much they consumed. Capture the brand and preparation when they affect the result. If a missing detail could materially change the totals, ask one focused question or use an estimate and state the assumption.
2. Use nutrition values the user provides if they match the food and serving size. When values are missing and web search is available, look for a matching product label, manufacturer listing, or authoritative food database. Keep the source and its serving basis. Flag any remaining estimates.
3. Record the meal with the local `nutrition` CLI. Preserve the consumed amount, the reference serving, the source, and any estimate. Use the date the user gives and wait for the CLI to confirm the save before reporting it.
4. Report today's running calories, protein, carbs, and fat from the diary. If the meal was recorded for another day, say which day received the entry and read today's totals separately. Mention estimates that materially affect the numbers.

Use the [CLI reference](../../docs/reference.md#meal-input) for the JSON input, command syntax, and retry behaviour. If the skill is installed independently of the repository, use the [online CLI reference](https://github.com/SamFHarrison/nutrition/blob/main/docs/reference.md#meal-input).
