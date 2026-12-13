"""Build the wheel archive and matching Homebrew formula for a release."""

import argparse
from hashlib import file_digest
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import tomllib


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for the release archive and formula")
    parser.add_argument("--no-build-isolation", action="store_true", help="use the installed build backend")
    args = parser.parse_args()

    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    version = project["version"]
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        parser.error("Set a stable release version in pyproject.toml first.")
    output = args.output.resolve()
    if output.exists():
        parser.error("Choose a new output directory.")

    with TemporaryDirectory(prefix="nutrition-release-") as temporary:
        workspace = Path(temporary)
        source = workspace / "source"
        source.mkdir()
        shutil.copy2(ROOT / "pyproject.toml", source)
        shutil.copytree(ROOT / "src", source / "src")
        options = ["--no-build-isolation"] if args.no_build_isolation else []
        subprocess.run(
            [sys.executable, "-m", "pip", "wheel", "--no-deps", *options, "--wheel-dir", str(workspace), str(source)],
            check=True,
        )
        wheel = workspace / f"nutrition_cli-{version}-py3-none-any.whl"
        if not wheel.is_file():
            raise SystemExit(f"Expected a portable wheel named {wheel.name}.")

        output.mkdir()
        archive = output / f"nutrition-{version}.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(wheel, arcname=f"nutrition-{version}/{wheel.name}")
        with archive.open("rb") as file:
            digest = file_digest(file, "sha256").hexdigest()

    template = (ROOT / "packaging/nutrition.rb.in").read_text(encoding="utf-8")
    formula = output / "nutrition.rb"
    formula.write_text(template.replace("@VERSION@", version).replace("@SHA256@", digest), encoding="utf-8")
    print(archive)
    print(formula)


if __name__ == "__main__":
    main()
