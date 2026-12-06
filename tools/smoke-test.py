#!/usr/bin/env python3
"""Exercise the dog snap; retain commands, output, and status for review."""
import argparse
import ipaddress
import json
import re
import subprocess
import time
from pathlib import Path


def answers_from(stdout):
    return [answer for response in json.loads(stdout)["responses"]
            for answer in response.get("answers", [])]


def has_record(kind):
    return lambda stdout: any(f" IN {kind} " in answer for answer in answers_from(stdout))


def has_dual_stack_answers(stdout):
    answers = answers_from(stdout)
    return all(any(f" IN {kind} " in answer for answer in answers)
               for kind in ("A", "AAAA"))


def has_short_addresses(stdout):
    lines = stdout.strip().splitlines()
    return bool(lines) and all(ipaddress.ip_address(line).version == 4 for line in lines)


def recipe_version():
    recipe = Path(__file__).resolve().parents[1] / "snap/snapcraft.yaml"
    match = re.search(r"^version:[ \t]*['\"]?([0-9]+\.[0-9]+\.[0-9]+)['\"]?[ \t]*$",
                      recipe.read_text(), re.MULTILINE)
    if not match:
        raise ValueError("Cannot read version from snap/snapcraft.yaml")
    return match.group(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", default="/snap/bin/dog")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--expected-version", help="Override the version read from the recipe")
    parser.add_argument("--output", default="smoke-results.json")
    options = parser.parse_args()
    try:
        expected_version = options.expected_version or recipe_version()
    except (OSError, ValueError) as error:
        parser.error(str(error))
    cases = [
        ("version", ["--version"], 0,
         lambda s: bool(re.search(rf"^v{re.escape(expected_version)}$", s, re.MULTILINE))),
        ("help", ["--help"], 0, lambda s: "--https" in s and "--tls" in s),
        ("record types", ["--list"], 0, lambda s: "HTTPS" in s and "SVCB" in s),
        ("bash completions", ["--completions", "bash"], 0, lambda s: "complete" in s),
        ("invalid option", ["--not-a-real-option"], 3, lambda s: True),
    ]
    if not options.offline:
        cases += [
            ("system resolver", ["example.com", "A", "--json"], 0, has_record("A")),
            ("default A and AAAA", ["example.com", "@1.1.1.1", "--json"], 0, has_dual_stack_answers),
            ("UDP", ["example.com", "A", "@1.1.1.1", "-U", "--json"], 0, has_record("A")),
            ("TCP", ["example.com", "A", "@1.1.1.1", "-T", "--json"], 0, has_record("A")),
            ("DNS over TLS", ["example.com", "A", "@1.1.1.1", "-S", "--json"], 0, has_record("A")),
            ("DNS over HTTPS", ["example.com", "A", "@1.1.1.1", "-H", "--json"], 0, has_record("A")),
            ("TXT", ["cloudflare.com", "TXT", "@1.1.1.1", "--json"], 0, has_record("TXT")),
            ("HTTPS records", ["cloudflare.com", "HTTPS", "@1.1.1.1", "--json"], 0, has_record("HTTPS")),
            ("reverse lookup", ["1.1.1.1", "@1.1.1.1", "--json"], 0, has_record("PTR")),
            ("short output", ["example.com", "A", "@1.1.1.1", "--short"], 0, has_short_addresses),
            ("NXDOMAIN short exit", ["dog-snap-smoke.invalid", "@1.1.1.1", "--short"], 2, lambda s: True),
        ]
    results = []
    for name, args, expected, check in cases:
        command = [options.binary, *args]
        started = time.monotonic()
        result = dict(name=name, command=command, passed=False, expected_exit_code=expected)
        try:
            process = subprocess.run(command, text=True, capture_output=True, timeout=25)
            result.update(exit_code=process.returncode, stdout=process.stdout, stderr=process.stderr)
            result["passed"] = process.returncode == expected and check(process.stdout)
        except subprocess.TimeoutExpired as error:
            result.update(error="Command exceeded 25 seconds",
                          stdout=(error.stdout or b"").decode(errors="replace"),
                          stderr=(error.stderr or b"").decode(errors="replace"))
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
            result["error"] = str(error)
        result["seconds"] = round(time.monotonic() - started, 3)
        results.append(result)
        print(f"{'PASS' if result['passed'] else 'FAIL'} {name} ({result['seconds']}s)", flush=True)
        if not result["passed"]:
            print(f"Expected exit {expected}; got {result.get('exit_code', 'no exit status')}", flush=True)
            print(result.get("error") or result.get("stderr") or result.get("stdout"), flush=True)
    Path(options.output).write_text(json.dumps(results, indent=2) + "\n")
    passed = sum(result["passed"] for result in results)
    print(f"{passed}/{len(results)} passed; results: {options.output}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
