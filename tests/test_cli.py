"""Exercise the installed CLI against disposable diaries."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


REFERENCE = Path(__file__).resolve().parents[1] / "docs/reference.md"
RICE = re.findall(r"```json\n(.*?)\n```", REFERENCE.read_text(), re.S)[0]
DAY = "2026-12-13"
RICE_TOTALS = {"calories_kcal": 195, "protein_g": 4.5, "carbs_g": 42, "fat_g": 0.6}


class NutritionCLI(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.database = self.directory / "diary.sqlite3"

    def invoke(self, *args, stdin=None, status=0, env=None):
        result = subprocess.run(
            [sys.executable, "-m", "nutrition.cli", *args], cwd=self.directory,
            input=stdin, capture_output=True, text=True, env=env, check=False,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        if status:
            self.assertEqual(result.stdout, "")
        else:
            self.assertEqual(result.stderr, "")
        return result

    def command(self, *args, stdin=None, status=0):
        result = self.invoke("--db", str(self.database), "--timezone=UTC", *args, "--json", stdin=stdin, status=status)
        return json.loads(result.stderr if status else result.stdout)

    def log_rice(self, *args, **kwargs):
        return self.command("log", "--input", "-", *args, stdin=RICE, **kwargs)

    def test_shell_and_json_use_same_diary(self):
        file = self.directory / "meal.json"
        file.write_text(RICE)
        logged = self.command("log", "--input", str(file))
        self.assertEqual(logged["day"]["totals"], RICE_TOTALS)
        self.assertEqual(logged["meal"]["items"][0]["reference"]["amount"]["quantity"], 100)
        self.command("log", "Yoghurt", "--date", DAY, "--calories", "120", "--protein", "15", "--carbs", "9", "--fat", "3")
        days = self.command("totals", "--from", DAY, "--to", "2026-12-14")["days"]
        self.assertEqual(days[0]["totals"], {"calories_kcal": 315, "protein_g": 19.5, "carbs_g": 51, "fat_g": 3.6})
        self.assertEqual(days[1]["meal_count"], 0)

    def test_retry_receipt_is_atomic_and_preserves_original_totals(self):
        with ThreadPoolExecutor(max_workers=2) as workers:
            requests = [workers.submit(self.log_rice, "--request-id", "lunch") for _ in range(2)]
            receipts = [request.result() for request in requests]
        original = next(receipt for receipt in receipts if not receipt["replayed"])
        self.assertEqual(sum(receipt["replayed"] for receipt in receipts), 1)
        self.log_rice("--request-id", "second-lunch")
        replay = self.log_rice("--request-id", "lunch")
        self.assertTrue(replay["replayed"])
        self.assertEqual(replay["meal"], original["meal"])
        self.assertEqual(replay["day"], original["day"])
        changed = self.command("log", "--input", "-", "--request-id", "lunch", stdin=RICE.replace("150", "151"), status=4)
        self.assertEqual(changed["error"]["code"], "conflict")
        self.assertEqual(self.command("totals", "--date", DAY)["days"][0]["meal_count"], 2)

    def test_invalid_input_does_not_create_diary(self):
        duplicate = RICE.replace('"label": "Lunch"', '"label": "Lunch", "label": "Second lunch"')
        error = self.command("log", "--input", "-", stdin=duplicate, status=2)
        self.assertEqual(error["error"]["code"], "invalid_input")
        self.command("log", "--input", "-", stdin="{", status=2)
        self.assertFalse(self.database.exists())

    def test_default_absent_diary_is_empty_and_override_is_an_error(self):
        result = self.invoke("totals", "--date", DAY, "--json", env={**os.environ, "HOME": str(self.directory)})
        self.assertEqual(json.loads(result.stdout)["days"][0]["meal_count"], 0)
        self.assertFalse((self.directory / "Library").exists())
        self.assertEqual(self.command("totals", status=1)["error"]["code"], "storage_error")

    def test_exact_math_and_diary_date_stay_independent_of_timezone(self):
        meal = json.loads(RICE)
        del meal["date"]
        meal["at"] = "2026-12-13T23:30:00-05:00"
        item = meal["items"][0]
        item["amount"]["quantity"] = item["reference"]["amount"]["quantity"]
        item["reference"]["nutrients"]["fat_g"] = 0
        payload = json.dumps(meal).replace('"fat_g": 0', '"fat_g": 1.0005')
        logged = self.command("log", "--input", "-", stdin=payload)
        self.assertEqual(logged["meal"]["date"], "2026-12-14")
        self.assertEqual(logged["meal"]["totals"]["fat_g"], 1.001)
        result = self.invoke("totals", "--timezone", "America/New_York", "--db", str(self.database), "--date", "2026-12-14", "--json")
        self.assertEqual(json.loads(result.stdout)["days"][0]["meal_count"], 1)

    def test_list_and_show_preserve_full_meal_and_sort_by_diary_time(self):
        first = self.log_rice()["meal"]
        meal = json.loads(RICE)
        del meal["date"]
        meal["at"] = "2026-12-13T18:00:00Z"
        item = meal["items"][0]
        item["estimate_note"] = "Portion weighed after cooking."
        item["source"] = {"kind": "web", "url": "https://example.org/rice"}
        second = self.command("log", "--input", "-", stdin=json.dumps(meal))["meal"]
        self.assertEqual(self.command("list", "--from", DAY, "--to", DAY)["meals"], [second, first])
        today = self.command("log", "--input", "-", stdin=RICE.replace(DAY, "today"))["meal"]
        active = self.command("list")["meals"]
        self.assertIn(today["id"], [meal["id"] for meal in active])
        self.assertEqual(len(self.command("list", "--all")["meals"]), 3)
        self.assertEqual(self.command("show", second["id"])["meal"], second)
        shown = self.invoke("show", second["id"], "--db", str(self.database))
        for expected in ("150 g", "Reference per 100 g", "https://example.org/rice", item["estimate_note"]):
            self.assertIn(expected, shown.stdout)
        self.assertEqual(self.command("show", "missing", status=3)["error"]["code"], "not_found")
        self.assertEqual(self.command("list", "--date", "2026-12-12")["meals"], [])
        self.command("list", "--all", "--date", DAY, status=2)

    def test_correct_updates_affected_days_and_refuses_stale_revisions(self):
        logged = self.log_rice("--request-id", "original")["meal"]
        item = json.loads(RICE)["items"][0]
        item["amount"]["quantity"] = 200
        patch = json.dumps({"items": [item], "date": "2026-12-14", "label": None})
        corrected = self.command("correct", logged["id"], "--input", "-", "--if-revision", "1", stdin=patch)
        meal = corrected["meal"]
        self.assertEqual(meal["revision"], 2)
        self.assertEqual(meal["created_at"], logged["created_at"])
        self.assertIsNone(meal["label"])
        self.assertEqual([day["date"] for day in corrected["days"]], [DAY, "2026-12-14"])
        self.assertEqual([day["totals"]["calories_kcal"] for day in corrected["days"]], [0, 260])
        stale = self.command("correct", logged["id"], "--date", DAY, "--if-revision", "1", status=4)
        self.assertEqual(stale["error"]["code"], "conflict")
        self.assertEqual(self.command("show", logged["id"])["meal"], meal)
        no_op = self.command("correct", logged["id"], "--input", "-", "--if-revision", "2", stdin=patch)
        self.assertEqual(no_op["meal"], meal)
        self.assertEqual(self.log_rice("--request-id", "original")["meal"], logged)

    def test_remove_and_restore_are_reversible_and_revision_guarded(self):
        logged = self.log_rice()["meal"]
        meal_id = logged["id"]
        removed = self.command("remove", meal_id, "--if-revision", "1")["meal"]
        self.assertEqual(removed["revision"], 2)
        self.assertIsNotNone(removed["removed_at"])
        self.assertEqual(self.command("totals", "--date", DAY)["days"][0]["meal_count"], 0)
        self.assertEqual(self.command("list", "--all")["meals"], [])
        self.assertEqual(self.command("list", "--all", "--include-removed")["meals"], [removed])
        self.assertEqual(self.command("show", meal_id)["meal"], removed)
        self.assertEqual(self.command("remove", meal_id)["meal"], removed)
        self.command("correct", meal_id, "--date", DAY, status=4)
        self.command("restore", meal_id, "--if-revision", "1", status=4)
        restored = self.command("restore", meal_id, "--if-revision", "2")
        self.assertEqual(restored["meal"]["revision"], 3)
        self.assertIsNone(restored["meal"]["removed_at"])
        self.assertEqual(restored["days"][0]["totals"], RICE_TOTALS)
        self.assertEqual(self.command("restore", meal_id)["meal"], restored["meal"])

    def test_reference_prints_the_installed_markdown_without_diary_config(self):
        env = {**os.environ, "NUTRITION_DB": "relative.sqlite3", "NUTRITION_TIMEZONE": "Invalid/Timezone"}
        result = self.invoke("reference", env=env)
        self.assertEqual(result.stdout, REFERENCE.read_text(encoding="utf-8"))
        self.assertFalse(list(self.directory.iterdir()))
        self.assertIn("reference", self.invoke("--help").stdout)
