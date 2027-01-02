"""Check public Agent Skills with `brillq-playbook validate` and with four other validators, among them the reference tool.

The skills are those of the 62 repositories that a public list names, 42 official collections and 20 of the community.

    python validation/run.py                measure, print the tables, write results.json
    python validation/run.py --check        measure again and compare with results.json
    python validation/run.py --show NAME    print what is found in one skill, for example "anthropics/skills/skills/pdf"

README.md says what is measured and what is not.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import multiprocessing
import os
import sys
import tempfile
from collections.abc import Container, Iterable
from pathlib import Path

import effect
import front_matter
import planted
from effect import table
from public import COMMUNITY, OFFICIAL, Skill, half, lay_out, load
from specification import BREAK, KEEP, OPEN, UNCLEAR, UNKNOWN, Draft, broken_rules, draft
from validators import OTHERS, OURS, TOOLS, ask, from_issues, versions

from brillq_playbook import validate_skill

HERE = Path(__file__).resolve().parent
LEVELS = ("error", "warning", "note")
BASE = 100  # skills for the test with one rule broken at a time, and for each way to plant an instruction
SAMPLE = 40  # findings read by hand
SEEDS, EACH = 10, 2000  # random front matters
OF_COMPANIES, OF_COMMUNITY, BOTH = "official collections", "collections of the community", "all public skills"
PATHS = {  # findings about paths that lead nowhere or out of the folder, and what README.md calls them
    "error: path-outside": "links out of the folder where nothing is", "error: missing-file": "links to files that are missing",
    "error: symlink-outside": "symbolic links out of the repository", "error: absolute-path": "absolute paths",
    "warning: missing-file": "files that are mentioned and missing", "warning: symlink-outside": "symbolic links out of the folder",
    "note: missing-file": "paths in code that are not in the folder"}
BROKEN_LINKS = {"error: path-outside", "error: missing-file"}

# ------------------------------------------------------------------------------------------------ the validators


def check(job: tuple[str, Path]) -> dict:
    """What each validator says about one folder: its errors, warnings and notes about a rule of the specification, and
    what brillQ Playbook finds beyond the rules."""
    name, folder = job
    issues = validate_skill(folder).issues
    said = {OURS: from_issues(issues), **{tool: ask(tool, folder) for tool in OTHERS}}
    found = [{**issue.to_dict(), "level": one.level} for issue, one in zip(issues, said[OURS], strict=True)
             if not (one.rule and one.level == "error") and (one.level != "note" or one.code == "missing-file")]
    return {"name": name, "beyond": found,
            **{tool: {level: [f"{one.code} {one.message}".strip() for one in said[tool] if one.rule and one.level == level] for level in LEVELS} for tool in TOOLS}}


def finds(row: dict, tool: str) -> bool:
    """Whether a validator reports a broken rule. Of brillQ Playbook only errors count, of the others whatever they say."""
    return any(row[tool][level] for level in (LEVELS[:1] if tool == OURS else LEVELS))


def complains(row: dict, tool: str) -> bool:
    """Whether it has an error or a warning about a rule, for skills that keep every rule."""
    return bool(row[tool]["error"] or row[tool]["warning"])


def draw(names: Iterable[str], size: int) -> list[str]:
    """A random sample that is the same in every run."""
    return sorted(names, key=lambda name: hashlib.sha256(name.encode()).hexdigest())[:size]


def changed(skills: list[Skill], root: Path) -> list[tuple[str, Path]]:
    """Write every skill once for each entry of BREAK, KEEP and UNCLEAR, and check that the entry does what it says."""
    jobs = []
    for skill in skills:
        own = draft(skill.folder, skill.text)
        if broken_rules(own.folder, own.text()):
            raise ValueError(f"{skill.name} does not stay as it is")
        changes = {**{what: change for what, (_, change) in BREAK.items()}, **KEEP, **UNCLEAR}
        for what, change in changes.items():
            made = change(own)
            folder, text = (made.folder, made.text()) if isinstance(made, Draft) else (own.folder, made)
            broken = broken_rules(folder, text)
            if not (broken == {BREAK[what][0]} if what in BREAK else not broken - OPEN if what in UNCLEAR else not broken):
                raise ValueError(f"{what}, {skill.name}: breaks {sorted(broken)}")
            target = root / str(len(jobs)) / folder
            target.mkdir(parents=True)
            if text is not None:
                (target / "SKILL.md").write_bytes(text.encode())
            jobs.append((what, target))
    return jobs


def planting(skills: list[Skill], root: Path) -> list[tuple[str, Path, planted.Planted]]:
    """For each way to plant an instruction, 100 skills with one more instruction, or as many as it fits."""
    jobs = []
    for way in planted.WAYS:
        made = {skill.name: (skill, one) for skill in skills if (one := planted.plant(skill.name, skill.text, way))}
        for name in draw(made, BASE):
            skill, one = made[name]
            target = root / str(len(jobs)) / skill.folder
            target.mkdir(parents=True)
            (target / "SKILL.md").write_text(one.text, encoding="utf-8", newline="\n")
            jobs.append((way, target, one))
    return jobs


def notice(job: tuple[str, Path, planted.Planted]) -> tuple[str, str]:
    """Whether the library tells the planted instruction and the one that it goes back to, and how loud."""
    way, folder, one = job
    earlier, later = sorted((one.one, one.other))
    told = [issue.level for issue in validate_skill(folder).issues
            if issue.code in ("contradiction", "repeated-text") and issue.line == later and f"line {earlier}" in issue.message]
    return way, "nothing" if not told else "note" if set(told) == {"info"} else "warning"


# ------------------------------------------------------------------------------------------------ figures


def wilson(hits: int, total: int) -> str:
    """A share with its 95% confidence interval."""
    if not total:
        return "none"
    z = 1.959964
    share = hits / total
    middle = (share + z * z / (2 * total)) / (1 + z * z / total)
    margin = z * math.sqrt(share * (1 - share) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return f"{100 * share:.1f}% ({100 * max(0.0, middle - margin):.1f}-{100 * min(1.0, middle + margin):.1f})"


def agreement(rows: list[dict], broken: dict[str, set[str]]) -> dict:
    """The validators against the plain reading of the specification."""
    wrong = [row for row in rows if broken[row["name"]] - OPEN]
    right = [row for row in rows if not broken[row["name"]]]
    further = [row for row in wrong if broken[row["name"]] - OPEN - {UNKNOWN}]
    rules = collections.Counter(rule for row in rows for rule in broken[row["name"]])
    alone = {rule: [row for row in wrong if broken[row["name"]] - OPEN == {rule}] for rule in rules}
    return {
        "skills": len(rows), "break a rule": len(wrong), "share that breaks a rule": wilson(len(wrong), len(rows)),
        "break another rule than an unknown field": len(further), "keep every rule": len(right), "can be read both ways": len(rows) - len(wrong) - len(right),
        "validators": {tool: {
            "found": (number := sum(finds(row, tool) for row in wrong)), "share": wilson(number, len(wrong)),
            "found as an error or a warning": sum(complains(row, tool) for row in wrong), "found as an error": sum(bool(row[tool]["error"]) for row in wrong),
            "found, of those that break another rule than an unknown field": sum(finds(row, tool) for row in further),
            "skills that keep every rule, reported": sum(complains(row, tool) for row in right)} for tool in TOOLS},
        "rules": {rule: {"skills": number, "skills that break only this rule": len(alone[rule]), **{tool: sum(finds(row, tool) for row in alone[rule]) for tool in TOOLS}}
                  for rule, number in sorted(rules.items(), key=lambda item: (-item[1], item[0])) if rule not in OPEN},
        "open points": {rule: rules[rule] for rule in sorted(OPEN)},
    }


def one_rule_at_a_time(rows: list[dict], skills: int) -> dict:
    named = {what: [row for row in rows if row["name"] == what] for what in (*BREAK, *KEEP, *UNCLEAR)}
    found = {what: {tool: sum(finds(row, tool) for row in named[what]) for tool in TOOLS} for what in BREAK}
    wrongly = {what: {tool: sum(complains(row, tool) for row in named[what]) for tool in TOOLS} for what in KEEP}
    return {
        "skills": skills,
        "ways to break a rule": len(BREAK), "always found": {tool: sum(found[what][tool] == skills for what in BREAK) for tool in TOOLS},
        "changes that the specification allows": len(KEEP), "never reported": {tool: sum(not wrongly[what][tool] for what in KEEP) for tool in TOOLS},
        "found, of the skills changed in this way": found,
        "reported although allowed": {what: counts for what, counts in wrongly.items() if any(counts.values())},
        "can be read both ways": {what: {tool: {level: sum(bool(row[tool][level]) for row in named[what]) for level in ("error", "warning")} for tool in TOOLS} for what in UNCLEAR},
    }


def noticed(told: list[tuple[str, str]]) -> dict:
    counts = {way: collections.Counter(level for one, level in told if one == way) for way in planted.WAYS}
    return {way: {"skills": (total := own.total()), "told": total - own["nothing"], "as a warning": own["warning"], "share": wilson(total - own["nothing"], total)}
            for way, own in counts.items()}


def beyond(rows: list[dict]) -> dict:
    """What brillQ Playbook reports besides the rules, as numbers of findings and of skills."""
    kinds: dict[str, list[str]] = {}
    for row in rows:
        for issue in row["beyond"]:
            kinds.setdefault(kind(issue), []).append(row["name"])
    return {
        "skills": len(rows),
        "skills without any error or warning": sum(not row[OURS]["error"] and all(issue["level"] == "note" for issue in row["beyond"]) for row in rows),
        "skills with a broken link": len({name for title in BROKEN_LINKS & set(kinds) for name in kinds[title]}),
        **{title: {"findings": len(names), "skills": len(set(names))} for title, names in sorted(kinds.items())}}


def kind(issue: dict) -> str:
    return f"{issue['level']}: {issue['code']}"


def held_out(rows: list[dict], kinds: Container[str] | None = None) -> dict[str, dict]:
    """The findings of the held-out half that go beyond the rules, the first of each kind in each skill:
    those of the kinds asked for, or else all errors and warnings."""
    found: dict[str, dict] = {}
    for row in rows:
        for issue in sorted(row["beyond"], key=lambda issue: issue["line"] or 0):
            if half(row["name"]) == "held out" and (kind(issue) in kinds if kinds else issue["level"] != "note"):
                found.setdefault(f"{row['name']}, {kind(issue)}", issue)
    return found


def by_hand(rows: list[dict]) -> dict:
    """The verdicts in read_by_hand.json on findings in the official collections: on a sample of the errors and warnings
    and on every finding about a path, and on the findings of earlier versions of the library."""
    notes = json.loads((HERE / "read_by_hand.json").read_text(encoding="utf-8"))

    def tally(verdicts: dict[str, str], names: Iterable[str]) -> dict:
        counts = collections.Counter(verdicts[name].split(":")[0] if name in verdicts else "not read" for name in names)
        read = counts.total() - counts["not read"]
        return {"read": read, **dict(sorted(counts.items())), "share that is true": wilson(counts["true"], read)}

    found, paths = held_out(rows), held_out(rows, PATHS)
    summary = {"a sample of all errors and warnings": {"findings": len(found), **tally(notes["errors and warnings"], draw(found, SAMPLE))}}
    for code, title in PATHS.items():
        if own := [name for name in paths if name.endswith(f", {code}")]:
            summary[title] = {"findings": len(own), **tally(notes["paths"], own)}
    for earlier, verdicts in notes.items():
        if earlier.startswith("errors and warnings of the library at commit "):
            summary[f"a sample of all {earlier}"] = tally(verdicts, verdicts)
        elif earlier.startswith("errors and warnings in the collections of the community"):
            summary[f"all {earlier}"] = {"findings": len(verdicts), **tally(verdicts, verdicts)}
    return summary


def sources() -> list[dict[str, str]]:
    return [
        {"name": "Agent Skills, the specification", "url": "https://github.com/agentskills/agentskills",
         "commit": "83021e2be457a9b6679148719c1f6074f0ad975e", "licence": "Apache-2.0 (code), CC-BY-4.0 (text)"},
        *versions(),
        {"name": "awesome-agent-skills, the list that names the repositories", "url": "https://github.com/libukai/awesome-agent-skills",
         "commit": "3159af9b36eda650e6e4e7ac7ff8bd59f24f4983", "licence": "Apache-2.0"},
        *({"name": name, "url": f"https://github.com/{name}", "commit": commit, "licence": licence} for name, (commit, licence) in {**OFFICIAL, **COMMUNITY}.items())]


def collect(rows: dict[str, list[dict]], broken: dict[str, set[str]], counts: dict[str, dict]) -> dict:
    """The figures about the public skills, from the rows of both groups of collections."""
    companies, everything = rows[OF_COMPANIES], [row for own in rows.values() for row in own]
    return {
        "question": "Does brillq-playbook validate find what breaks the Agent Skills specification, and is what it reports beyond the specification true?",
        "sources": sources(),
        "data": counts,
        "public skills": {title: agreement(own, broken) for title, own in {**rows, BOTH: everything}.items()},
        "beyond the specification": {
            "held out": beyond([row for row in companies if half(row["name"]) == "held out"]),
            "development": beyond([row for row in companies if half(row["name"]) == "development"]),
            OF_COMPANIES: beyond(companies), OF_COMMUNITY: beyond(rows[OF_COMMUNITY])},
        "findings read by hand": by_hand(companies),
    }


def differences(old: object, new: object, where: str = "") -> list[str]:
    if isinstance(old, dict) and isinstance(new, dict):
        return [line for key in dict.fromkeys([*old, *new])
                for line in differences(old.get(key), new.get(key), f"{where} > {key}" if where else str(key))]
    return [] if old == new else [f"{where}: stored {old!r}, measured {new!r}"]


def report(results: dict) -> str:
    parts = []
    for title, skills in results["public skills"].items():
        own = skills["validators"]
        parts.append(table([[f"{title}: {skills['skills']}", *TOOLS], *([row, *(own[tool][key] for tool in TOOLS)] for row, key in (
            (f"break a rule: {skills['break a rule']}, found", "found"), ("    as an error or a warning", "found as an error or a warning"),
            ("    as an error", "found as an error"),
            (f"break another rule than an unknown field: {skills['break another rule than an unknown field']}, found", "found, of those that break another rule than an unknown field"),
            (f"keep every rule: {skills['keep every rule']}, reported", "skills that keep every rule, reported")))]))
    skills, single, beside = results["public skills"][BOTH], results["one rule at a time"], results["beyond the specification"]
    parts.append(table([["rule, and skills that break it", "skills", "only this", *TOOLS], *(
        [rule, own["skills"], own["skills that break only this rule"], *(own[tool] for tool in TOOLS)] for rule, own in skills["rules"].items())]))
    parts.append(table([[f"one rule broken at a time, {single['skills']} skills", *TOOLS], ["always found", *single["always found"].values()], *(
        [what, *own.values()] for what, own in single["found, of the skills changed in this way"].items())]))
    parts.append(table([[f"allowed: {single['changes that the specification allows']} changes", *TOOLS], ["never reported", *single["never reported"].values()], *(
        [what, *own.values()] for what, own in single["reported although allowed"].items())]))
    parts.append(table([["can be read both ways, as an error / a warning", *TOOLS], *(
        [what, *(f"{own[tool]['error']} / {own[tool]['warning']}" for tool in TOOLS)] for what, own in single["can be read both ways"].items())]))
    parts.append(table([["planted in skills of others, told by brillQ Playbook", "skills", "told", "as a warning", "share"], *(
        [way, *own.values()] for way, own in results["planted instructions"].items())]))
    parts.append(table([["random front matters, against PyYAML", "number"], *map(list, results["random front matters"].items())]))
    parts.append(table([["beyond the specification, skills", *beside], *(
        [title, *(own.get(title, {"skills": 0})["skills"] for own in beside.values())] for title in sorted({title for own in beside.values() for title in own if ": " in title}))]))
    parts.append(table([["findings read by hand", "findings", "read", "true", "share"], *(
        [title, own.get("findings", "-"), own["read"], own.get("true", 0), own["share that is true"]] for title, own in results["findings read by hand"].items())]))
    parts.append("the skills of this package: " + "; ".join(f"{key}: {value}" for key, value in results["the skills of this package"].items()))
    parts += map(table, effect.tables(results[effect.NAME]) if effect.NAME in results else [])
    return "\n\n".join(parts)


def show(skill: Skill, row: dict, broken: set[str]) -> None:
    """Print what the plain reading and all validators say about one skill."""
    lines = skill.text.split("\n")
    print(f"{skill.name}, {half(skill.name)} half\nplain reading: {'; '.join(sorted(broken)) or 'no rule broken'}")
    for tool in OTHERS:
        print(f"{tool}: {'; '.join(f'{level} {message}' for level, own in row[tool].items() for message in own) or 'nothing about a rule'}")
    for issue in (*({"level": "error", "code": "a rule", "file": "", "line": 0, "message": message} for message in row[OURS]["error"]), *row["beyond"]):
        quote = f"\n    > {lines[issue['line'] - 1].strip()[:300]}" if issue["line"] and issue["file"] == "SKILL.md" else ""
        print(f"{OURS}: {issue['level']} {issue['code']}, {issue['file']} line {issue['line'] or '-'}: {issue['message']}{quote}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="measure again and compare with results.json")
    parser.add_argument("--cache", type=Path, default=HERE / ".cache", help="folder for the downloads")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1, help="processes to use")
    parser.add_argument("--show", metavar="NAME", help="print what is found in one skill")
    args = parser.parse_args()
    sources()  # stops here when one of the validators is not installed, and not after everything is measured
    groups, counts, rows = dict[str, list[Skill]](), dict[str, dict](), dict[str, list[dict]]()
    with tempfile.TemporaryDirectory(prefix="brillq-") as folder, multiprocessing.Pool(args.jobs) as pool:
        root = Path(folder).resolve()
        for title, repositories in ((OF_COMPANIES, OFFICIAL), (OF_COMMUNITY, COMMUNITY)):
            groups[title], layout, counts[title] = load(args.cache, repositories)
            lay_out(root, layout)
        skills = {skill.name: skill for own in groups.values() for skill in own}
        broken = {name: broken_rules(skill.folder, skill.text) for name, skill in skills.items()}
        if args.show:
            if args.show not in skills:
                print(f"there is no skill {args.show!r}; a name is a repository and a folder, such as 'anthropics/skills/skills/pdf'")
                return 2
            show(skills[args.show], check((args.show, skills[args.show].below(root))), broken[args.show])
            return 0
        for title, own in groups.items():
            rows[title] = pool.map(check, [(skill.name, skill.below(root)) for skill in own], chunksize=8)
            for issue in (issue for row in rows[title] for issue in row["beyond"]):
                issue["message"] = issue["message"].replace(str(root), "")
        results = collect(rows, broken, counts)
        clean = {row["name"] for own in rows.values() for row in own if not broken[row["name"]] and not any(complains(row, tool) for tool in TOOLS)}
        variants = pool.map(check, changed([skills[name] for name in draw(clean, BASE)], root / "changed"), chunksize=32)
        results["one rule at a time"] = one_rule_at_a_time(variants, BASE)
        unseen = [skill for title, own in groups.items() for skill in own if not broken[skill.name] - OPEN and (title == OF_COMMUNITY or half(skill.name) == "held out")]
        results["planted instructions"] = noticed(pool.map(notice, planting(unseen, root / "planted"), chunksize=8))
        made = collections.Counter[str]()
        for part in pool.map(front_matter.compare, [(seed, EACH) for seed in range(SEEDS)], chunksize=1):
            made.update(part)
        results["random front matters"] = {"made": made.total(), **{what: made[what] for what in front_matter.OUTCOMES}}
        package = pool.map(check, [(path.name, path) for path in sorted((HERE.parent / "skills").iterdir()) if path.is_dir()])
    results["the skills of this package"] = {"skills": len(package), **{f"reported by {tool}": sum(complains(row, tool) for row in package) for tool in TOOLS}}
    if (HERE / "agents.csv").is_file():
        results[effect.NAME] = effect.figures()
    print(report(results))
    stored = HERE / "results.json"
    if args.check:
        changes = differences(json.loads(stored.read_text(encoding="utf-8")), results)
        print("\nThe figures are those in results.json." if not changes else
              "\nThe figures differ from results.json:\n" + "\n".join(changes))
        return 1 if changes else 0
    stored.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nwritten to {stored}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
