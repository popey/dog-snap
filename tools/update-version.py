#!/usr/bin/env python3
"""Validate a stable upstream tag and optionally update the snap recipe.

Print validated key=value outputs for GitHub Actions. Missing/invalid tags and
invalid recipes fail without modifying the recipe. Older releases are ignored.
"""
import argparse
import re
import sys
from pathlib import Path

RECIPE = Path(__file__).resolve().parents[1] / "snap/snapcraft.yaml"
VERSION = r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
VERSION_LINE = re.compile(
    r"^version:[ \t]*(['\"]?)([^'\"\s]+)\1[ \t]*$", re.MULTILINE
)


def version_tuple(value):
    match = re.fullmatch(VERSION, value)
    if not match:
        raise ValueError(f"Expected a stable X.Y.Z version, got {value!r}")
    return tuple(map(int, match.groups()))


def update(recipe, tag, apply=False):
    if not tag.startswith("v"):
        raise ValueError(f"Expected an upstream vX.Y.Z tag, got {tag!r}")
    version = tag[1:]
    latest = version_tuple(version)
    text = recipe.read_text()
    matches = list(VERSION_LINE.finditer(text))
    if len(matches) != 1:
        raise ValueError("Expected exactly one top-level version in snapcraft.yaml")
    current = matches[0].group(2)
    needs_update = latest > version_tuple(current)
    if needs_update and apply:
        recipe.write_text(VERSION_LINE.sub(f"version: '{version}'", text, count=1))
    return {
        "current_version": current,
        "version": version,
        "tag": tag,
        "needs_update": str(needs_update).lower(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("--recipe", type=Path, default=RECIPE)
    parser.add_argument("--apply", action="store_true", help="Write a newer version to the recipe")
    args = parser.parse_args()
    try:
        outputs = update(args.recipe, args.tag, args.apply)
    except (OSError, ValueError) as error:
        print(f"::error::{error}", file=sys.stderr)
        return 1
    for key, value in outputs.items():
        print(f"{key}={value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
