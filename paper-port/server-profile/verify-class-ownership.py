#!/usr/bin/env python3
"""Offline assembly inventory check; not a launch-time classloader policy."""
import argparse
from collections import Counter
from pathlib import Path, PurePosixPath
import re
import sys
import zipfile

OWNED_LIST = Path(__file__).resolve().with_name("owned-classes.txt")
ARCHIVE_MEMBER = re.compile(r"\.(?:jar|zip)$", re.I)

def fabric_classes(layer):
    """Yield base and versioned Fabric classes, preserving duplicate entries."""
    if layer.is_symlink():
        raise ValueError(f"symlink is not an inspected class layer: {layer}")
    if layer.is_dir():
        def names():
            for p in layer.rglob("*"):
                if p.is_symlink():
                    raise ValueError(f"symlink in class layer: {p}")
                if p.is_file():
                    yield p.relative_to(layer).as_posix()
        yield from filter_fabric(names(), layer)
    elif layer.is_file():
        with zipfile.ZipFile(layer) as archive:
            yield from filter_fabric(
                (entry.filename for entry in archive.infolist() if not entry.is_dir()), layer
            )
    else:
        raise ValueError(f"class layer does not exist: {layer}")

def filter_fabric(names, layer):
    for raw in names:
        if "\\" in raw or raw.startswith("/") or ".." in PurePosixPath(raw).parts:
            raise ValueError(f"non-canonical class/archive entry: {raw}")
        if ARCHIVE_MEMBER.search(raw):
            raise ValueError(
                f"nested archives are not inspected; supply extracted class layers: {raw} in {layer}"
            )
        if not raw.endswith(".class"):
            continue
        candidate = re.sub(r"^META-INF/versions/[0-9]+/", "", raw)
        if candidate.startswith("net/fabricmc/"):
            yield candidate, raw

def owner_names(layer, errors):
    seen = Counter()
    for name, raw in fabric_classes(layer):
        if raw != name:
            errors.append(f"versioned Fabric definition disallowed: {raw} in {layer}")
        seen[name] += 1
    return seen

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("owner", type=Path, help="one parent/server layer containing the full Fabric overlay")
    parser.add_argument("other", type=Path, nargs="*", help="other effective unpacked class layers/flat jars; no Fabric ownership")
    ns = parser.parse_args()
    expected = set(OWNED_LIST.read_text(encoding="utf-8").splitlines())
    errors = []
    got = owner_names(ns.owner, errors)
    for name in sorted(expected - got.keys()):
        errors.append(f"missing from server owner: {name}")
    for name in sorted(got.keys() - expected):
        errors.append(f"out-of-scope Fabric definition: {name} in {ns.owner}")
    for name, count in sorted(got.items()):
        if count != 1:
            errors.append(f"duplicate Fabric definition: {name} in {ns.owner} ({count})")
    for layer in ns.other:
        for name in sorted(owner_names(layer, errors)):
            errors.append(f"second or unreviewed Fabric class layer: {name} in {layer}")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"PASS single Fabric class owner; {len(expected)} exact entries; no alternate provided definitions")
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(f"Unable to verify class ownership: {exc}", file=sys.stderr)
        sys.exit(1)
