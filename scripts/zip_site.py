"""Zip the contents of a folder so index.html sits at the top of the archive."""

from __future__ import annotations

import os
import sys
import zipfile


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: zip_site.py <folder> <output.zip>", file=sys.stderr)
        return 2
    src, dst = sys.argv[1], sys.argv[2]
    if not os.path.isfile(os.path.join(src, "index.html")):
        print(f"{src}/index.html not found: build the web app first", file=sys.stderr)
        return 1
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, _dirs, files in os.walk(src):
            for name in files:
                path = os.path.join(root, name)
                zf.write(path, os.path.relpath(path, src).replace(os.sep, "/"))
    print(f"wrote {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
