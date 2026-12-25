"""Require manual captures or a reviewed no-screen reason for new modules."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "docs/site"


def captured(record):
    if not isinstance(record, dict):
        return False
    image = Path(record.get("image") or "")
    if image.is_absolute() or ".." in image.parts or image.suffix != ".png":
        return False
    path = SITE / "img" / image
    return (
        record.get("source") == "emulator panel UART"
        and record.get("caption")
        and record.get("remix")
        and re.fullmatch("[0-9a-f]{64}", record.get("firmware_sha256") or "")
        and path.is_file()
        and path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    )


def main(base):
    added = subprocess.check_output(
        ["git", "diff", "--find-renames", "--diff-filter=A", "--name-only",
         f"{base}...HEAD", "--", "modules/*/manifest.py"],
        cwd=ROOT, text=True,
    )
    records = json.loads((SITE / "screenshots.json").read_text())
    failed = False
    for path in added.splitlines():
        manifest = Path(path)
        if len(manifest.parts) != 3:
            continue
        module = manifest.parent.name
        shots = records.get(module, {})
        if shots and all(captured(record) for record in shots.values()):
            continue
        readme = ROOT / manifest.parent / "README.md"
        if not shots and readme.exists() and re.search(
            r"^<!-- no-screen: (\S.*?) -->$", readme.read_text(), re.MULTILINE
        ):
            print(f"{module}: review the no-screen reason in {readme.relative_to(ROOT)}")
            continue
        print(f"{module}: missing or invalid manual capture. See docs/contributing/SCREENSHOTS.md")
        failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
