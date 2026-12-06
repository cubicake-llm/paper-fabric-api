#!/usr/bin/env python3
"""Stage the exact command + tick Java closure; never build or write to Paper."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile

PATCHED = "net/fabricmc/fabric/api/event/lifecycle/v1/ServerTickEvents.java"
HERE = Path(__file__).resolve().parent
FORK = HERE.parents[1]

def within(path):
    parsed = PurePosixPath(path)
    if parsed.is_absolute() or ".." in parsed.parts or parsed.as_posix() != path:
        raise ValueError(f"invalid relative path: {path}")
    return parsed

def exact(blob, digest):
    if hashlib.sha256(blob).hexdigest() != digest:
        raise ValueError(f"did not match pinned source digest {digest}")
    return blob

def git(cwd, *args):
    p = subprocess.run(["git", "-C", str(cwd), *args],
                       check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p.stdout

def stage(destination, mode):
    cfg = json.loads((HERE.parent / "start-tick.json").read_bytes())
    upstream, command = cfg["upstream_commit"], cfg["command_port_commit"]
    if cfg["schema"] != 1 or any(not re.fullmatch("[a-f0-9]{40}", x) for x in (upstream, command)):
        raise ValueError("invalid commit pins or profile version")
    if git(FORK, "rev-parse", f"{command}^").decode().strip() != upstream:
        raise ValueError("retained command commit does not descend directly from pinned upstream")
    exact((FORK / within(cfg["mixin_source_path"])).read_bytes(), cfg["mixin_source_sha256"])
    source_lock = exact((HERE / "source-lock.tsv").read_bytes(), cfg["upstream_sources_lock_sha256"])
    bridge = within(cfg["bridge_destination"])
    if not bridge.as_posix().startswith("net/fabricmc/fabric/") or bridge.suffix != ".java":
        raise ValueError("invalid bridge destination")
    bridge_content = exact((FORK / within(cfg["bridge_source_path"])).read_bytes(), cfg["bridge_source_sha256"])
    patch = FORK / within(cfg["paper_sibling_scope_patch"])
    exact(patch.read_bytes(), cfg["paper_sibling_scope_patch_sha256"])
    if destination.exists() or destination.is_symlink():
        raise ValueError("output must not already exist")
    with tempfile.TemporaryDirectory(prefix=".fabric-stage-", dir=destination.parent) as tempdir:
        copied = Path(tempdir) / "sources"
        copied.mkdir()
        expected = set()
        for row in source_lock.decode("utf-8").splitlines():
            ref, digest, raw_path = row.split("\t")
            within(raw_path)
            if ref not in (upstream, command) or "/src/main/java/" not in raw_path:
                raise ValueError("invalid source entry origin")
            relative = within(raw_path.split("/src/main/java/", 1)[1])
            if relative in expected or relative == bridge or relative.suffix != ".java" or \
               not relative.as_posix().startswith("net/fabricmc/fabric/"):
                raise ValueError("duplicate or out-of-scope inventory path")
            expected.add(relative)
            file = copied / relative
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(exact(git(FORK, "show", f"{ref}:{raw_path}"), digest))
        if len(expected) != 11 or PurePosixPath(PATCHED) not in expected:
            raise ValueError("unexpected closure source count")
        expected.add(bridge)
        (copied / bridge).parent.mkdir(parents=True, exist_ok=True)
        (copied / bridge).write_bytes(bridge_content)
        if mode == "runtime":
            git(copied, "init", "--quiet")
            git(copied, "apply", "--check", "--whitespace=error", "--", str(patch))
            git(copied, "apply", "--whitespace=error", "--", str(patch))
            exact((copied / PATCHED).read_bytes(), cfg["paper_sibling_scope_postimage_sha256"])
            import shutil
            shutil.rmtree(copied / ".git")
        got = {PurePosixPath(p.relative_to(copied).as_posix()) for p in copied.rglob("*") if p.is_file()}
        if got != expected:
            raise ValueError("copied directory differs from locked source inventory")
        if destination.exists() or destination.is_symlink():
            raise ValueError("output appeared while staging; nothing overwritten")
        os.rename(copied, destination)
    print(f"PASS staged {len(expected)} verified {mode} sources; no Paper files changed")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["reference", "runtime"])
    p.add_argument("output", type=Path, help="new source directory within an existing parent directory")
    a = p.parse_args()
    try:
        destination = a.output.parent.resolve(strict=True) / a.output.name
        stage(destination, a.mode)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print("Could not stage server profile:", error, file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
