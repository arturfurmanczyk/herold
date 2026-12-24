#!/usr/bin/env python3
"""Runs the skill cases with `claude -p` and grades them by the text rules of each case.

    python evals/run.py [--case N] [--times K] [--model sonnet] [--jobs J] --yes

Without --yes it only says how many runs it would make.
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CASES = REPO / "evals" / "cases"
RESULTS = REPO / "evals" / "results"
PLUGIN = REPO / "plugins" / "herold"

START_CHARS = 800  # what counts as "at the start" of an answer
FLAGS = re.IGNORECASE | re.MULTILINE
FROZEN = re.compile(r"<!-- herold:frozen:start -->.*?<!-- herold:frozen:end -->", re.DOTALL)
KEYS = {"must", "must_not", "files", "absent", "frozen", "questions"}
PLACES = ("all", "answer", "files", "start")
# No blanket Write or Edit: acceptEdits already allows them in the copy, and nowhere else.
TOOLS = "Read,Glob,Grep,Skill,Bash(uv run:*),PowerShell(uv run:*)"


def find_cases(cases_dir):
    found = [p for p in cases_dir.iterdir() if (p / "expect.yml").is_file()]
    return sorted(found, key=lambda p: int(p.name.split("-")[0]))


def rule_parts(rule):
    return (rule, "all") if isinstance(rule, str) else (rule["re"], rule.get("in", "all"))


def check_expect(expect):
    """A typo in a rule must stop the run, not let every answer pass."""
    if set(expect) - KEYS:
        raise ValueError(f"unknown keys: {sorted(set(expect) - KEYS)}")
    if not any(expect.get(key) for key in ("must", "must_not", "files", "absent")):
        raise ValueError("no rule that can fail")
    for rule in expect.get("must", []) + expect.get("must_not", []):
        pattern, where = rule_parts(rule)
        if where not in PLACES:
            raise ValueError(f"unknown place: {where}")
        try:
            re.compile(pattern, FLAGS)
        except re.error as error:
            raise ValueError(f"bad pattern {pattern}: {error}") from None
    return expect


def load_expect(case):
    return check_expect(json.loads((case / "expect.yml").read_text(encoding="utf-8")))


def copy_project(case, work):
    shutil.copytree(case / "project", work)


def read(path):
    return path.read_text(encoding="utf-8-sig", errors="replace")


def read_docx(path):
    """The text of a .docx, one paragraph per line. Read as bytes it is compressed noise, in which a
    rule about single letters would find hits at random."""
    try:
        with zipfile.ZipFile(path) as archive:
            xml = archive.read("word/document.xml").decode("utf-8", errors="replace")
    except (zipfile.BadZipFile, KeyError):
        return ""
    return html.unescape(re.sub(r"<[^>]+>", "", xml.replace("</w:p>", "\n")))


def snapshot(root):
    """Text of every file under product/."""
    return {p.relative_to(root).as_posix(): read_docx(p) if p.suffix == ".docx" else read(p)
            for p in sorted((root / "product").rglob("*")) if p.is_file()}


def added_text(before, after):
    """The lines a run added: what the project said before proves nothing."""
    added = []
    for name, text in after.items():
        old = set(before.get(name, "").splitlines())
        added += [line for line in text.splitlines() if line not in old]
    return "\n".join(added)


def grade(expect, answer, before, work):
    """Returns the list of broken rules; empty means pass."""
    after = snapshot(work)
    files = added_text(before, after)
    places = {"all": answer + "\n" + files, "answer": answer, "files": files, "start": answer[:START_CHARS]}
    failures = []
    for key, wanted in (("must", True), ("must_not", False)):
        for rule in expect.get(key, []):
            pattern, where = rule_parts(rule)
            if bool(re.search(pattern, places[where], FLAGS)) != wanted:
                failures.append(f"{key}: {pattern}" + ("" if where == "all" else f" (in {where})"))
    failures += [f"missing file: {name}" for name in expect.get("files", []) if not any(work.glob(name))]
    failures += [f"file must not exist: {name}" for name in expect.get("absent", []) if any(work.glob(name))]
    if expect.get("frozen"):
        failures += [f"frozen block changed: {name}" for name, text in before.items()
                     if FROZEN.findall(text) and FROZEN.findall(after.get(name, "")) != FROZEN.findall(text)]
    return failures


def run_once(case, claude, model, timeout, keep):
    """One run on a fresh copy of the case; keeps the answer, product/ and the grade in `keep`."""
    expect = load_expect(case)
    # The temporary folder has a neutral name: the case name would tell the model what is tested.
    with tempfile.TemporaryDirectory(prefix="herold-", ignore_cleanup_errors=True) as temp:
        work = Path(temp) / "project"
        copy_project(case, work)
        before = snapshot(work)
        command = [*claude, "-p", "--model", model, "--plugin-dir", str(PLUGIN),
                   "--setting-sources", "project,local", "--permission-mode", "acceptEdits",
                   "--allowedTools", TOOLS, "--disallowedTools", "WebSearch,WebFetch"]
        env = {**os.environ, "UV_PYTHON_PREFERENCE": "only-system"}
        try:
            done = subprocess.run(command, cwd=work, env=env, capture_output=True, timeout=timeout,
                                  input=(case / "prompt.md").read_bytes().replace(b"\r\n", b"\n"))
            answer = done.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")
            errors = done.stderr.decode("utf-8", errors="replace")
            failures = [f"claude exit {done.returncode}: {errors.strip()[-500:]}"] if done.returncode else []
        except subprocess.TimeoutExpired:
            answer, failures = "", [f"claude did not finish in {timeout} s"]
        failures += grade(expect, answer, before, work)

        keep.mkdir(parents=True)
        (keep / "answer.md").write_text(answer, encoding="utf-8")
        (keep / "grade.json").write_text(
            json.dumps({"model": model, "failures": failures}, ensure_ascii=False, indent=2), encoding="utf-8")
        if (work / "product").is_dir():
            shutil.copytree(work / "product", keep / "product")
    return failures


def main(argv=None, claude=None, cases_dir=CASES, results_dir=RESULTS):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Run the Herold skill cases.")
    parser.add_argument("--case", type=int, help="number of one case; default all")
    parser.add_argument("--times", type=int, default=1, help="runs per case")
    parser.add_argument("--model", default="sonnet")
    parser.add_argument("--timeout", type=int, default=900, help="seconds per run")
    parser.add_argument("--jobs", type=int, default=1, help="runs at the same time")
    parser.add_argument("--yes", action="store_true", help="really call claude")
    args = parser.parse_args(argv)

    cases = [case for case in find_cases(cases_dir)
             if args.case is None or int(case.name.split("-")[0]) == args.case]
    if not cases or args.times < 1 or args.jobs < 1:
        print("nothing to run: check --case, --times and --jobs", file=sys.stderr)
        return 2
    total = len(cases) * args.times
    if not args.yes:
        print(f"Would make {total} runs of claude ({args.model}), {len(cases)} cases x {args.times}. "
              "Add --yes to run them.")
        return 0
    if claude is None:
        program = shutil.which("claude")
        if not program:
            print("claude not found on PATH", file=sys.stderr)
            return 2
        claude = [program]

    out = results_dir / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    passed = 0
    runs = [(case, number) for number in range(1, args.times + 1) for case in cases]
    with ThreadPoolExecutor(args.jobs) as pool:
        graded = pool.map(lambda r: run_once(r[0], claude, args.model, args.timeout, out / f"{r[0].name}-{r[1]}"), runs)
        for (case, number), failures in zip(runs, graded):
            passed += not failures
            print(f"{'FAIL' if failures else 'PASS'} {case.name} #{number}", flush=True)
            for failure in failures:
                print(f"  {failure}")
    print(f"\n{passed}/{total} passed. Answers and files: {out}")
    print("\nFor a human to check in the answers (no guess may be given as a fact):")
    for case in cases:
        for question in load_expect(case).get("questions", []):
            print(f"- {case.name}: {question}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
