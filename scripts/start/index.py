#!/usr/bin/env python3
"""Start packages in their own native NixOS containers and report whether they run.

A package with a start test (passthru.startTest) is built as a NixOS test: a small virtual
machine starts one declarative container with the package, and the test fails unless its
units, ports and script are up. Everything happens inside the Nix build, so nothing is left
on the host except store paths. One test runs at a time: a machine needs a lot of memory,
and worktrees that share this machine would otherwise start several at once.
"""

import argparse
import contextlib
import dataclasses
import fcntl
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCK_NAME = "nur-packages-start-test.lock"
LOG_LINES = 40


@dataclasses.dataclass(frozen=True)
class Outcome:
    name: str
    status: str
    seconds: float = 0.0
    detail: list[str] = dataclasses.field(default_factory=list)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("packages", nargs="*", metavar="PACKAGE", help="package names, run one after the other")
    parser.add_argument("--all", action="store_true", help="every package that has a start test")
    parser.add_argument("--list", action="store_true", help="show which packages have a start test")
    parser.add_argument("--rebuild", action="store_true", help="repeat a test that already passed")
    args = parser.parse_args(argv)
    if args.list and (args.all or args.packages or args.rebuild):
        parser.error("--list takes no other argument")
    if args.all and args.packages:
        parser.error("--all takes no package names")
    if not (args.all or args.list or args.packages):
        parser.error("name a package, or pass --all or --list")
    return args


def nix(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["nix", *args], cwd=ROOT, capture_output=True, text=True, check=False)


def last_message(result: subprocess.CompletedProcess) -> str:
    lines = result.stderr.strip().splitlines()
    return lines[-1] if lines else "no message"


def current_system() -> str:
    result = nix("eval", "--raw", "--impure", "--expr", "builtins.currentSystem")
    if result.returncode:
        raise SystemExit(f"cannot read the system: {last_message(result)}")
    return result.stdout.strip()


def start_test_table(system: str) -> dict[str, bool]:
    """Maps every package of the system to whether it has a start test."""
    result = nix(
        "eval",
        "--json",
        f".#packages.{system}",
        "--apply",
        "ps: builtins.mapAttrs (_: pkg: pkg ? startTest) ps",
    )
    if result.returncode:
        raise SystemExit(f"cannot evaluate the packages: {last_message(result)}")
    return json.loads(result.stdout)


def installable(system: str, name: str) -> str:
    return f".#packages.{system}.{name}.startTest"


def plan_names(args: argparse.Namespace, table: dict[str, bool]) -> list[str]:
    if args.all:
        return sorted(name for name, has_test in table.items() if has_test)
    return list(args.packages)


def missing_status(name: str, table: dict[str, bool]) -> str:
    return "no start test" if name in table else "unknown package"


def build_command(target: str, rebuild: bool) -> list[str]:
    command = ["nix", "build", "--no-link"]
    if rebuild:
        # Builds the test again and compares the result with the store path of the earlier run.
        command.append("--rebuild")
    return [*command, target]


def tail(text: str, count: int = LOG_LINES) -> list[str]:
    return text.splitlines()[-count:]


def run_test(name: str, system: str, rebuild: bool) -> Outcome:
    target = installable(system, name)
    started = time.monotonic()
    result = subprocess.run(build_command(target, rebuild), cwd=ROOT, capture_output=True, text=True, check=False)
    seconds = time.monotonic() - started
    if result.returncode == 0:
        return Outcome(name, "ok", seconds)
    drv = subprocess.run(
        ["nix", "eval", "--raw", f"{target}.drvPath"], cwd=ROOT, capture_output=True, text=True, check=False
    ).stdout.strip()
    log = subprocess.run(["nix", "log", drv], cwd=ROOT, capture_output=True, text=True, check=False).stdout
    return Outcome(name, "failed", seconds, tail(log or result.stderr))


def format_outcome(outcome: Outcome) -> str:
    if outcome.status == "ok" or outcome.status == "failed":
        head = f"{outcome.name}: {outcome.status} ({outcome.seconds:.0f} s)"
        return "\n".join([head, *(f"    {line}" for line in outcome.detail)])
    return f"{outcome.name}: {outcome.status}"


def exit_status(outcomes: list[Outcome]) -> int:
    return 0 if all(outcome.status == "ok" for outcome in outcomes) else 1


def render_list(table: dict[str, bool]) -> str:
    return "\n".join(
        f"{name}: {'start test' if has_test else 'no start test'}" for name, has_test in sorted(table.items())
    )


@contextlib.contextmanager
def exclusive(directory: Path | None = None):
    """Holds a lock file, so that one start test runs at a time on this machine, across worktrees."""
    if directory is None:
        directory = Path(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir())
    with open(directory / LOCK_NAME, "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("waiting for another start test to finish", flush=True)
            fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    system = current_system()
    table = start_test_table(system)
    if args.list:
        print(render_list(table))
        return 0
    outcomes: list[Outcome] = []
    with exclusive():
        for name in plan_names(args, table):
            if table.get(name) is None:
                outcomes.append(Outcome(name, missing_status(name, table)))
            elif not table[name]:
                outcomes.append(Outcome(name, "no start test"))
            else:
                outcome = run_test(name, system, args.rebuild)
                outcomes.append(outcome)
            print(format_outcome(outcomes[-1]), flush=True)
    return exit_status(outcomes)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
