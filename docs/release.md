# Release through Homebrew

## Prepare the release

After the release PR merges, build the archive from the merged checkout. Keep the version in `pyproject.toml` aligned with the GitHub tag. The script produces a portable wheel in a release archive and a formula with that archive's SHA-256 checksum.

```sh
python3 scripts/build_release.py /tmp/nutrition-v0.1.0
```

Publish the checked archive from the reviewed commit and add the generated `nutrition.rb` to `Formula/` in the `SamFHarrison/homebrew-tap` repository. Keep the archive and formula from the same build.

```sh
gh release create v0.1.0 /tmp/nutrition-v0.1.0/nutrition-0.1.0.tar.gz \
  --repo SamFHarrison/nutrition --target "$(git rev-parse HEAD)" --generate-notes
```

## Verify the published tap

The install command becomes available once the GitHub release and tap formula are both published. Homebrew installs the Python runtime declared in the formula.

```sh
brew install SamFHarrison/tap/nutrition
brew test SamFHarrison/tap/nutrition
nutrition --version

verify_dir="$(mktemp -d)"
cd "$verify_dir"
nutrition log "Example" --db "$verify_dir/diary.sqlite3" \
  --calories 120 --protein 15 --carbs 9 --fat 3
nutrition totals --db "$verify_dir/diary.sqlite3"
```

Expect version `0.1.0` and totals of 120 kcal, 15 g protein, 9 g carbs, and 3 g fat.
