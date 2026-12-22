"""Keep constraints_test.txt equal to Home Assistant's own package constraints.

pytest-homeassistant pins Home Assistant, and Home Assistant pins its
dependencies' versions in ``homeassistant/package_constraints.txt``. pip
doesn't apply that file by itself, so a new release of a dependency (in
December 2026 habluetooth 10, which dropped what pytest-homeassistant's
bluetooth fixture patches) could break the tests overnight. CI installs the
test tools with ``pip install -r requirements_test.txt -c constraints_test.txt``
and then runs ``--check``: the file must be the installed Home Assistant's,
so it can't drift from the version requirements_test.txt pins.

After bumping pytest-homeassistant in requirements_test.txt: install it in a
fresh venv without the constraints, run this script (it writes the file),
then install again with them and run the tests.

Usage: python3 scripts/ha_constraints.py [--check]
"""

from __future__ import annotations

import argparse
from importlib import metadata
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "constraints_test.txt"


def header(version: str) -> str:
    """The lines above Home Assistant's own (its version, how to update)."""
    return (
        f"# Home Assistant {version}'s homeassistant/package_constraints.txt, as it\n"
        "# ships in its wheel. CI installs requirements_test.txt with it (-c), so a\n"
        "# new release of a dependency can't break the tests; scripts/ha_constraints.py\n"
        "# writes it and checks it. Don't edit by hand.\n\n"
    )


def expected() -> str:
    """The file as it should be, from the installed Home Assistant."""
    version = metadata.version("homeassistant")
    files = metadata.files("homeassistant") or []
    source = next(
        (f for f in files if str(f) == "homeassistant/package_constraints.txt"), None
    )
    if source is None:
        raise SystemExit("homeassistant/package_constraints.txt is not installed")
    return header(version) + Path(str(source.locate())).read_text(encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail unless constraints_test.txt equals the installed Home Assistant's",
    )
    args = parser.parse_args()
    want = expected()
    if args.check:
        have = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if have != want:
            print(
                "constraints_test.txt is not the installed Home Assistant's "
                f"({metadata.version('homeassistant')}): run scripts/ha_constraints.py",
                file=sys.stderr,
            )
            return 1
        print(
            f"constraints_test.txt = Home Assistant {metadata.version('homeassistant')}"
        )
        return 0
    OUT.write_text(want, encoding="utf-8")
    print(f"wrote {OUT.name} (Home Assistant {metadata.version('homeassistant')})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
