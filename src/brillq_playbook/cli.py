"""Command line: brillq-playbook list | show | install | status | validate | benchmark."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from . import __version__
from ._console import echo, one_line, report_option, run_cli, save_report
from .benchmark import collect, summarize, to_text
from .install import TARGETS, Skill, bundled, get, install, status, target_dir
from .validate import validate

HELP = """Agent Skills for building agent systems, with an installer, a validator and an eval benchmark.

examples:
  brillq-playbook list
  brillq-playbook install                          # all skills into ./.agents/skills
  brillq-playbook install --client claude --user   # into ~/.claude/skills
  brillq-playbook show brillq-agent-tools
  brillq-playbook validate path/to/skills          # any skills, not only these
  brillq-playbook benchmark my-skill-workspace/iteration-1
"""


def _count(number: int, word: str) -> str:
    return f"{number} {word}{'' if number == 1 else 's'}"


def _free(path: Path) -> Path:
    """The place for benchmark.json: a name that is free, an empty file or a benchmark that this tool wrote before. Any
    other file is left as it is, as with --report, so that a slip of the hand cannot cost a grading or a note."""
    if path.is_file():
        with path.open(encoding="utf-8", errors="replace") as file:
            begins = file.read(200)
        if begins and not re.match(r'\s*\{\s*"run_summary"', begins):
            raise ValueError(one_line(f"{path} is there and is not a benchmark of this tool, so it is not written over; give another name with --out"))
    return path


def _get(name: str) -> Skill:
    try:
        return get(name)
    except KeyError as error:
        raise ValueError(error.args[0]) from None  # a KeyError would be shown with quotes around it


def _where(args: argparse.Namespace) -> Path:
    return target_dir(args.client, args.user, args.path)


def _add_target(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--client", choices=list(TARGETS), default="agents",
                        help="agents: .agents/skills, read by many clients (default); claude: .claude/skills")
    parser.add_argument("--user", action="store_true", help="install in your home folder instead of the project")
    parser.add_argument("--path", help="any other skills folder")


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="brillq-playbook", description=HELP,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=f"brillq-playbook {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)
    report_option(sub.add_parser("demo", help="a short tour on built-in sample data, no setup needed"))
    sub.add_parser("list", help="the bundled skills")
    p = sub.add_parser("show", help="print a skill (or one of its files)")
    p.add_argument("skill", help="name of a bundled skill")
    p.add_argument("--file", default="SKILL.md", help="a file inside the skill, for example evals/evals.json")
    p.add_argument("--path", action="store_true", help="print the folder path only")
    p = sub.add_parser("install", help="copy skills to where agents load them")
    p.add_argument("skills", nargs="*", help="skill names (default: all)")
    _add_target(p)
    p.add_argument("--force", action="store_true", help="replace folders changed locally (they are moved to .skill-backups)")
    p.add_argument("--dry-run", action="store_true", help="say what would be done, and do nothing")
    p = sub.add_parser("status", help="compare installed skills with this version")
    _add_target(p)
    p = sub.add_parser("validate", help="check skills against the specification and for common problems")
    p.add_argument("paths", nargs="*", help="skill folders or folders holding skills (default: the bundled skills)")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.add_argument("--fail-on", choices=["error", "warning"], default="error", help="exit code 1 on errors (default), or also on warnings")
    p.add_argument("--quiet", action="store_true", help="show only skills with problems")
    report_option(p)
    p = sub.add_parser("benchmark", help="aggregate graded eval runs into benchmark.json")
    p.add_argument("iteration", help="an iteration folder of an eval workspace")
    p.add_argument("--primary", help="configuration measured (default: with_skill or the first one)")
    p.add_argument("--baseline", help="configuration compared against (default: without_skill or old_skill)")
    p.add_argument("--out", help="where to write benchmark.json (default: inside the iteration folder); no other file is written over")
    p.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args(argv)

    if args.cmd == "list":
        for skill in bundled():
            echo(f"{skill.name:<34} {skill.summary}")
        return 0
    if args.cmd == "show":
        skill = _get(args.skill)
        if args.path:
            echo(skill.path)
            return 0
        target = skill.path / args.file
        files = sorted(p.relative_to(skill.path).as_posix() for p in skill.path.rglob("*") if p.is_file())
        if Path(args.file).as_posix() not in files:
            raise ValueError(f"{args.file} is not in {skill.name}; its files are: {', '.join(files)}")
        echo(target.read_text(encoding="utf-8"), end="")
        return 0
    if args.cmd == "install":
        chosen = [_get(name) for name in args.skills] if args.skills else bundled()
        where = _where(args)
        echo(f"{'would install into' if args.dry_run else 'installing into'} {one_line(where)}")
        results = install(chosen, where, __version__, force=args.force, dry_run=args.dry_run)
        for result in results:
            echo(f"  {result}")
        return 1 if any(r.status == "skipped" for r in results) else 0
    if args.cmd == "status":
        where = _where(args)
        echo(one_line(where))
        for result in status(bundled(), where, __version__):
            echo(f"  {result}")
        return 0
    if args.cmd == "validate":
        paths = [Path(p) for p in args.paths] or [bundled()[0].path.parent]
        absent = [str(p) for p in paths if not p.exists()]
        if absent:
            raise ValueError(f"no such file or folder: {', '.join(absent)}")
        reports = validate(paths)
        if not reports:
            raise ValueError("no skills found (a skill is a folder with a SKILL.md file)")
        if args.report:
            from . import visual

            save_report(args.report, visual.draw(reports), visual.html(reports))
        if args.json:
            echo(json.dumps([r.to_dict() for r in reports], indent=2, ensure_ascii=False))
        else:
            for report in reports:
                if args.quiet and not report.issues:
                    continue
                state = "ok" if report.ok else "invalid"
                echo(f"{one_line(report.name or report.path.name)} ({one_line(report.path)}): {state}, about {report.tokens:,} tokens, {report.lines} lines")
                order = {"error": 0, "warning": 1, "info": 2}
                for issue in sorted(report.issues, key=lambda i: (order[i.level], i.file, i.line or 0)):
                    echo(f"  {issue}")
            errors = sum(r.count("error") for r in reports)
            warnings = sum(r.count("warning") for r in reports)
            echo(f"{_count(len(reports), 'skill')}, {_count(errors, 'error')}, {_count(warnings, 'warning')}")
        fail = {"error": ("error",), "warning": ("error", "warning")}[args.fail_on]
        return 1 if any(i.level in fail for r in reports for i in r.issues) else 0
    out = _free(Path(args.out) if args.out else Path(args.iteration) / "benchmark.json")  # before any work is done
    summary = summarize(collect(Path(args.iteration)), args.primary, args.baseline)
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    echo(json.dumps(summary, indent=2, ensure_ascii=False) if args.json else to_text(summary))
    if not args.json:
        echo(f"\nwritten to {one_line(out)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Entry point: welcome screen without arguments, the demo, and messages instead of tracebacks."""
    from . import demo

    return run_cli(_main, "brillq-playbook", argv, intro=demo.intro, demo=demo.run)
