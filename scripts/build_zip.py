"""Build dist/watchfor.zip, the manual-install archive attached to each release.

Unzip it into Home Assistant's configuration folder (``/config``). It holds

- ``custom_components/watchfor/``: the integration, exactly the files the
  Marketplace installs (the card ships as the built bundle only, plus its
  gzip copy), and
- ``blueprints/automation/watchfor/``: the blueprints.

The archive is reproducible: files are taken from git (tracked files only),
sorted, and stored with one timestamp (``SOURCE_DATE_EPOCH``, else the time of
the last commit) and fixed permissions, so the same commit always gives the
same bytes and the same SHA-256.

Usage: python3 scripts/build_zip.py [--out dist/watchfor.zip]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
INCLUDE = ("custom_components/watchfor/", "blueprints/automation/watchfor/")
BUNDLE = "custom_components/watchfor/frontend/watchfor-card.js"
# The same bundle pre-compressed: Home Assistant sends it to browsers that accept gzip.
BUNDLE_GZ = f"{BUNDLE}.gz"


def tracked_files() -> list[str]:
    """Return the tracked files that go into the archive, sorted."""
    out = subprocess.run(
        ["git", "ls-files", "-z", "--", *INCLUDE],
        cwd=ROOT,
        check=True,
        capture_output=True,
    ).stdout.decode()
    files = sorted(f for f in out.split("\0") if f)
    # The integration folder ships only runtime files: no sources or tooling.
    frontend = [
        f for f in files if f.startswith("custom_components/watchfor/frontend/")
    ]
    if frontend != [BUNDLE, BUNDLE_GZ]:
        raise SystemExit(f"unexpected files in the card folder: {frontend}")
    return files


def timestamp() -> tuple[int, int, int, int, int, int]:
    """Return the archive timestamp (UTC) as a zip date_time tuple."""
    epoch = (
        os.environ.get("SOURCE_DATE_EPOCH")
        or subprocess.run(
            ["git", "log", "-1", "--format=%ct"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    )
    t = time.gmtime(max(int(epoch), 315532800))  # zip can't store before 1980
    return (t.tm_year, t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec)


def main() -> None:
    """Write the archive and print its name, size and SHA-256."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=ROOT / "dist" / "watchfor.zip")
    args = parser.parse_args()

    manifest = json.loads(
        (ROOT / "custom_components/watchfor/manifest.json").read_text()
    )
    files = tracked_files()
    date_time = timestamp()

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for name in files:
            info = zipfile.ZipInfo(name, date_time=date_time)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            info.create_system = 3  # Unix, so the permissions above apply
            zf.writestr(info, (ROOT / name).read_bytes(), compresslevel=9)

    digest = hashlib.sha256(args.out.read_bytes()).hexdigest()
    print(
        f"{args.out.name} {manifest['version']}: {len(files)} files, "
        f"{args.out.stat().st_size} bytes, sha256 {digest}"
    )


if __name__ == "__main__":
    main()
