"""Stage publishable GitHub Pages files and stamp version.json with the commit SHA."""

from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path

SHA_RE = re.compile(r"^[0-9a-f]{40}$")
REPO_NAME = "CAPDESIS/capdesis.github.io"
ROOT_FILES = ("index.html", "404.html")
SITE_DIRS = ("photos_class",)


def build_site(source_root: Path, out_dir: Path, sha: str) -> Path:
    normalized = sha.strip().lower()
    if not SHA_RE.match(normalized):
        raise ValueError(f"Expected a 40-hex commit SHA, got {sha!r}")

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    for rel in ROOT_FILES:
        src = source_root / rel
        if not src.is_file():
            raise FileNotFoundError(f"Missing required site file: {src}")
        shutil.copy2(src, out_dir / rel)

    for rel_dir in SITE_DIRS:
        src_dir = source_root / rel_dir
        if not src_dir.is_dir():
            raise FileNotFoundError(f"Missing required site directory: {src_dir}")
        shutil.copytree(src_dir, out_dir / rel_dir)

    version_path = out_dir / "version.json"
    version_path.write_text(
        json.dumps({"sha": normalized, "repo": REPO_NAME}, indent=2) + "\n",
        encoding="utf-8",
    )
    return version_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--sha", required=True)
    args = parser.parse_args(argv)
    build_site(args.source.resolve(), args.out.resolve(), args.sha)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
