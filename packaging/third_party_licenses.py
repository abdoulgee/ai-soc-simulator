"""Print the licences of the libraries and fonts that are part of the built frontend.

Usage: third_party_licenses.py <frontend directory>. Python dependencies are not included: they are
downloaded by pip during installation and carry their own licences.
"""

import json
import sys
from pathlib import Path


def main() -> None:
    frontend = Path(sys.argv[1])
    lock = json.loads((frontend / "package-lock.json").read_text())
    for location, package in sorted(lock["packages"].items()):
        name = location.removeprefix("node_modules/")
        # Tailwind is a build tool, but its base styles end up in the built CSS.
        if not location or (package.get("dev") and name != "tailwindcss"):
            continue
        directory = frontend / location
        if package.get("optional") and not directory.is_dir():
            continue
        texts = [
            path.read_text(errors="replace").strip()
            for path in sorted(directory.iterdir())
            if path.is_file() and path.name.upper().startswith(("LICENSE", "LICENCE", "NOTICE"))
        ]
        if not texts:
            sys.exit(f"No licence file found for {name}. Add it by hand before releasing.")
        print("=" * 80)
        print(f"{name} {package['version']} ({package.get('license', 'see below')})")
        print("=" * 80)
        print("\n\n".join(texts), end="\n\n")


if __name__ == "__main__":
    main()
