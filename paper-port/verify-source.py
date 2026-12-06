#!/usr/bin/env python3
"""Compile the allowlisted source and run a model using explicit, local dependencies."""
import argparse
import json
import os
import pathlib
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--java-home", type=pathlib.Path, required=True)
parser.add_argument("--classpath", required=True,
                    help="Server implementation JAR, its libraries, JetBrains annotations, and Fabric Sponge Mixin JAR")
parser.add_argument("--output", type=pathlib.Path, required=True, help="An empty local compiler output directory")
args = parser.parse_args()
args.java_home = args.java_home.resolve()
args.output = args.output.resolve()
classpath = os.pathsep.join(str(pathlib.Path(part).resolve()) for part in args.classpath.split(os.pathsep))
here = pathlib.Path(__file__).resolve().parent
root = here.parent
manifest = json.loads((here / "command-registration.json").read_text(encoding="utf-8"))
args.output.mkdir(parents=True, exist_ok=True)
if any(args.output.iterdir()):
    parser.error("output directory must be empty")

grouped = manifest["runtimeSourceSets"]
runtime = [root / group["sourceRoot"] / file for group in grouped for file in group["files"]]
mixin = manifest["mixin"]
mixin_file = root / mixin["sourceRoot"] / (mixin["class"].replace(".", "/") + ".java")
probe = here / "tests" / "CommandRegistrationProbe.java"
subprocess.run([str(args.java_home / "bin" / "javac"), "-proc:none", "--release", "25", "-cp", classpath,
                "-d", str(args.output), *map(str, [*runtime, mixin_file, probe])], check=True)
print("PASS source-only compilation against supplied server APIs", flush=True)
subprocess.run([str(args.java_home / "bin" / "java"), "-cp", os.pathsep.join((str(args.output), classpath)),
                "net.fabricmc.fabric.porttest.CommandRegistrationProbe"], cwd=args.output, check=True)
