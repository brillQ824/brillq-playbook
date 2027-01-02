"""Aggregate graded eval runs of a skill into benchmark.json.

Reads the workspace layout of the Agent Skills evaluation guide::

    iteration-1/
        eval-<name>/
            with_skill/      grading.json, timing.json   (or run-1/, run-2/, ... each with them)
            without_skill/   grading.json, timing.json

and reports pass rate, time and tokens per configuration, the difference the
skill makes with its interval, and which assertions tell the configurations apart.

What a grader wrote is taken strictly. A mark is true or false, a time and a
number of tokens are not negative; anything else is refused with the name of the
file, because a benchmark that guesses says nothing. A mark that is missing is
not a failed one: it counts in no rate and is listed.
"""

from __future__ import annotations

import json
import math
import statistics
from collections.abc import Callable
from dataclasses import dataclass, field
from os.path import lexists
from pathlib import Path
from typing import Any

from ._console import one_line

BASELINES = ("without_skill", "old_skill", "baseline")
RESULTS = ("assertion_results", "expectations")  # as the evaluation guide and as the skill-creator of Anthropic call them
MARKS = {"true": True, "yes": True, "pass": True, "passed": True, "false": False, "no": False, "fail": False, "failed": False}
FEWEST = 4  # tasks for an interval


@dataclass
class Run:
    """One run of one task. ``passed`` and ``total`` count the assertions that have a mark."""

    eval: str
    config: str
    path: Path
    passed: int
    total: int
    seconds: float | None
    tokens: int | None
    assertions: dict[str, bool] = field(default_factory=dict)
    ungraded: list[str] = field(default_factory=list)  # the assertions without a mark
    notes: list[str] = field(default_factory=list)

    @property
    def pass_rate(self) -> float | None:
        """The share of the marks that are true, or None when nobody graded the run."""
        return self.passed / self.total if self.total else None


def _once(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for key, value in pairs:
        if key in found:
            raise ValueError(f"'{key}' stands twice in one object")
        found[key] = value
    return found


def _no_number(name: str) -> float:
    raise ValueError(f"{name} is not a number of JSON")


def _load(path: Path, problems: list[str]) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_once, parse_constant=_no_number)
    except (OSError, ValueError, RecursionError) as error:
        problems.append(f"{path}: {error}")
        return {}
    if isinstance(data, dict):
        return data
    problems.append(f"{path}: expected an object")
    return {}


def _shown(value: object) -> str:
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= 60 else f"{text[:57]}..."


def _mark(value: object) -> bool | None:
    """True, false, or None where there is no mark. Graders sometimes write the words as text."""
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().lower() in MARKS:
        return MARKS[value.strip().lower()]
    raise ValueError(f"{_shown(value)} is no mark; write true or false, or leave it out when nobody graded this")


def _amount(value: object, whole: bool = False) -> float | None:
    """A time or a number of things, or None where there is none."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        raise ValueError(f"{_shown(value)} is not a number")
    if value < 0:
        raise ValueError(f"{_shown(value)} is negative")
    if whole and value != int(value):
        raise ValueError(f"{_shown(value)} is not a whole number")
    return value


def _marks(grading: dict[str, Any], path: Path, run: Run, problems: list[str]) -> None:
    lists = {key: grading[key] for key in RESULTS if grading.get(key) is not None}
    for key, results in lists.items():
        if not isinstance(results, list) or not all(isinstance(r, dict) for r in results):
            problems.append(f"{path}: {key} must be a list of objects")
            return
    told = [results for results in lists.values() if results]
    if len({json.dumps([(r.get("text"), r.get("passed")) for r in results]) for results in told}) > 1:
        problems.append(f"{path}: {' and '.join(RESULTS)} do not say the same; leave one of them out")
        return
    for i, result in enumerate(told[0] if told else [], 1):
        text = label = str(result.get("text") or f"assertion {i}")
        number = 2
        while label in run.assertions or label in run.ungraded:
            label, number = f"{text} ({number})", number + 1
        try:
            mark = _mark(result.get("passed"))
        except ValueError as error:
            problems.append(f"{path}: passed of \"{label}\": {error}")
            continue
        if mark is None:
            run.ungraded.append(label)
        else:
            run.assertions[label] = mark
    run.passed, run.total = sum(run.assertions.values()), len(run.assertions)


def _summary(grading: dict[str, Any], path: Path, run: Run, problems: list[str]) -> None:
    """The counts in ``summary``: they stand in for the marks when a file has none, and have to agree with them otherwise."""
    summary = grading.get("summary")
    if summary is None:
        return
    if not isinstance(summary, dict):
        problems.append(f"{path}: summary must be an object")
        return
    try:
        passed, total = (_amount(summary.get(key), whole=True) for key in ("passed", "total"))
    except ValueError as error:
        problems.append(f"{path}: summary: {error}")
        return
    if passed is None or total is None:
        return
    if passed > total:
        problems.append(f"{path}: summary: {passed:g} passed of {total:g}")
    elif not run.assertions and not run.ungraded:
        run.passed, run.total = int(passed), int(total)
    elif passed != run.passed or total not in (run.total, run.total + len(run.ungraded)):
        run.notes.append(f"the summary says {passed:g} of {total:g} passed, the marks say {run.passed} of {run.total}; the marks count")


def _run(eval_name: str, config: str, folder: Path, problems: list[str]) -> Run:
    run = Run(eval_name, config, folder, 0, 0, None, None)
    path, clock = folder / "grading.json", folder / "timing.json"
    grading = _load(path, problems) if lexists(path) else {}
    _marks(grading, path, run, problems)
    _summary(grading, path, run, problems)
    timing, where = (_load(clock, problems), clock) if lexists(clock) else (grading.get("timing"), path)
    if timing is None:
        timing = {}
    if not isinstance(timing, dict):
        problems.append(f"{path}: timing must be an object")
        return run
    amounts: dict[str, float | None] = {}
    for key in ("duration_ms", "total_duration_seconds", "total_tokens"):
        try:
            amounts[key] = _amount(timing.get(key), whole=key == "total_tokens")
        except ValueError as error:
            problems.append(f"{where}: {key}: {error}")
    milliseconds, seconds, tokens = (amounts.get(key) for key in ("duration_ms", "total_duration_seconds", "total_tokens"))
    if milliseconds is not None and seconds is not None and abs(milliseconds / 1000 - seconds) > 1:  # less is rounding
        problems.append(f"{where}: duration_ms says {milliseconds / 1000:g} s and total_duration_seconds {seconds:g} s; leave one of them out")
    run.seconds = seconds if milliseconds is None else milliseconds / 1000
    run.tokens = None if tokens is None else int(tokens)
    return run


def _ran(folder: Path) -> bool:
    """Whether a folder is that of a run, graded or not. A link that leads nowhere is there, and reading it says so."""
    return folder.is_dir() and (lexists(folder / "grading.json") or lexists(folder / "timing.json") or (folder / "outputs").is_dir())


def collect(iteration: Path) -> list[Run]:
    """Every run under an iteration folder. A run or an assertion that nobody graded is there too and has no mark.
    Values that cannot be a result raise one ValueError that names them all."""
    runs, problems = list[Run](), list[str]()
    for eval_dir in sorted(p for p in Path(iteration).iterdir() if p.is_dir()):
        for config_dir in sorted(p for p in eval_dir.iterdir() if p.is_dir()):
            folders = [p for p in sorted(config_dir.iterdir()) if _ran(p)]
            if lexists(config_dir / "grading.json") or (not folders and _ran(config_dir)):
                folders.insert(0, config_dir)
            runs += [_run(eval_dir.name, config_dir.name, folder, problems) for folder in folders]
    if problems:
        named = [one_line(problem) for problem in problems]
        raise ValueError(named[0] if len(named) == 1 else "\n  ".join([f"{len(named)} values cannot be results:", *named]))
    if not runs:
        raise ValueError(one_line(f"no grading.json files under {iteration}"))
    if not any(run.total for run in runs):
        raise ValueError(one_line(f"no mark in any grading.json under {iteration}, the first one missing in {runs[0].path}"))
    return runs


def _stats(values: list[float]) -> dict[str, float | None]:
    return {"mean": round(statistics.fmean(values), 4) if values else None,
            "stddev": round(statistics.stdev(values), 4) if len(values) > 1 else None}


MEASURES: dict[str, Callable[[Run], float | None]] = {
    "pass_rate": lambda run: run.pass_rate, "time_seconds": lambda run: run.seconds, "tokens": lambda run: run.tokens}


def _values(runs: list[Run], key: str) -> list[float]:
    return [float(v) for v in map(MEASURES[key], runs) if v is not None]


def _by_task(runs: list[Run], primary: str, baseline: str, key: str) -> list[tuple[float, int]]:
    """The mean difference within each task that both configurations ran, so that neither gains from easier tasks, and
    its weight: a task counts as often as it was run by the configuration with fewer runs."""
    found = []
    for name in sorted({r.eval for r in runs}):
        a, b = (_values([r for r in runs if r.eval == name and r.config == c], key) for c in (primary, baseline))
        if a and b:
            found.append((statistics.fmean(a) - statistics.fmean(b), min(len(a), len(b))))
    return found


def _mean(tasks: list[tuple[float, int]]) -> float:
    return sum(difference * weight for difference, weight in tasks) / sum(weight for _, weight in tasks)


def _student(free: int) -> float:
    """How far from 0 Student's t stays in 95% of all cases, for two or more degrees of freedom. Its distribution is then
    a finite sum (Abramowitz and Stegun 26.7.3 and 26.7.4)."""
    low, high, odd = 1.9, 13.0, free % 2
    while high - low > 1e-9:
        middle = (low + high) / 2
        angle = math.atan(middle / math.sqrt(free))
        part = total = math.cos(angle) if odd else 1.0
        for k in range(2 + odd, free - 1, 2):
            part *= (k - 1) / k * math.cos(angle) ** 2
            total += part
        inside = 2 / math.pi * (angle + math.sin(angle) * total) if odd else math.sin(angle) * total
        low, high = (middle, high) if inside < 0.95 else (low, middle)
    return (low + high) / 2


def _interval(tasks: list[tuple[float, int]]) -> tuple[float, float] | None:
    """The 95% interval of the mean difference. It comes from how much the tasks differ among themselves, because runs
    of one task are alike: the t interval of paired differences, with the tasks as clusters."""
    count, mean = len(tasks), _mean(tasks) if tasks else 0.0
    spread = math.sqrt(sum((weight * (difference - mean)) ** 2 for difference, weight in tasks))
    if count < FEWEST or spread < 1e-12:
        return None
    reach = _student(count - 1) * spread / sum(weight for _, weight in tasks) * math.sqrt(count / (count - 1))
    return mean - reach, mean + reach


def summarize(runs: list[Run], primary: str | None = None, baseline: str | None = None) -> dict[str, Any]:
    """The benchmark.json content."""
    configs = sorted({r.config for r in runs}, key=lambda c: (c in BASELINES, c))
    for chosen in (primary, baseline):
        if chosen is not None and chosen not in configs:
            raise ValueError(f"no runs of the configuration '{chosen}'; there are {', '.join(configs)}")
    baseline = baseline or next((c for c in BASELINES if c in configs and c != primary), None)
    primary = primary or next((c for c in ("with_skill", *configs) if c in configs and c != baseline), None)
    if primary is not None and primary == baseline:
        raise ValueError(f"'{primary}' cannot be compared with itself")
    summary: dict[str, Any] = {}
    for config in configs:
        mine = [r for r in runs if r.config == config]
        summary[config] = {"runs": len(mine), "graded": sum(r.total > 0 for r in mine), **{key: _stats(_values(mine, key)) for key in MEASURES}}
    result: dict[str, Any] = {"run_summary": summary}
    if primary and baseline:
        tasks = {key: _by_task(runs, primary, baseline, key) for key in MEASURES}
        summary["delta"] = {key: round(_mean(found), 4) + 0.0 if found else None for key, found in tasks.items()}
        intervals: dict[str, list[float] | None] = {}
        for key, found in tasks.items():
            ends = _interval(found)
            if ends and key == "pass_rate":
                ends = max(ends[0], -1.0), min(ends[1], 1.0)
            intervals[key] = [round(end, 4) + 0.0 for end in ends] if ends else None
        ran = [{r.eval for r in runs if r.config == c and r.total} for c in (primary, baseline)]
        result["compared"] = {"primary": primary, "baseline": baseline, "evals": sorted(ran[0] & ran[1]),
                              "left_out": sorted(ran[0] ^ ran[1]), "delta_ci95": intervals}
        result["assertions"] = _assertions(runs, primary, baseline)
    result["evals"] = {
        name: {config: round(statistics.fmean(rates), 4) if rates else None
               for config in configs if (mine := [r for r in runs if r.eval == name and r.config == config])
               for rates in [_values(mine, "pass_rate")]}
        for name in sorted({r.eval for r in runs})
    }
    result["not_graded"] = {"runs": [_place(r) for r in runs if not r.total],
                            "assertions": [f"{_place(r)}: {text}" for r in runs if r.total for text in r.ungraded]}
    result["notes"] = [f"{_place(r)}/grading.json: {note}" for r in runs for note in r.notes]
    return result


def _place(run: Run) -> str:
    """The folder of a run below the iteration."""
    return "/".join([run.eval, run.config] + ([run.path.name] if run.path.name != run.config else []))


def _assertions(runs: list[Run], primary: str, baseline: str) -> dict[str, list[str]]:
    rates: dict[tuple[str, str], dict[str, list[bool]]] = {}
    for run in runs:
        for text, passed in run.assertions.items():
            rates.setdefault((run.eval, text), {}).setdefault(run.config, []).append(passed)
    groups: dict[str, list[str]] = {"skill_only": [], "baseline_only": [], "always_pass": [], "always_fail": [], "flaky": []}
    for (eval_name, text), by_config in sorted(rates.items()):
        if primary not in by_config or baseline not in by_config:
            continue
        a = sum(by_config[primary]) / len(by_config[primary])
        b = sum(by_config[baseline]) / len(by_config[baseline])
        label = f"{eval_name}: {text}"
        if 0 < a < 1 or 0 < b < 1:
            groups["flaky"].append(label)
        if a == 1 and b == 1:
            groups["always_pass"].append(label)
        elif a == 0 and b == 0:
            groups["always_fail"].append(label)
        elif b == 0:
            groups["skill_only"].append(label)
        elif a == 0:
            groups["baseline_only"].append(label)
    return groups


def to_text(result: dict[str, Any]) -> str:
    """A short summary for the terminal."""
    lines = []
    summary = result["run_summary"]
    for config, data in summary.items():
        if config == "delta":
            continue
        rate, secs, toks = data["pass_rate"], data["time_seconds"], data["tokens"]
        part = f"{one_line(config):<14} {data['runs']:>3} {'run ' if data['runs'] == 1 else 'runs'}  pass rate " + ("not graded" if rate["mean"] is None else f"{rate['mean']:.0%}")
        if rate["stddev"] is not None:
            part += f" (sd {rate['stddev']:.2f})"
        if secs["mean"] is not None:
            part += f"  time {secs['mean']:.1f} s"
        if toks["mean"] is not None:
            part += f"  tokens {toks['mean']:,.0f}"
        lines.append(part)
    compared = result.get("compared", {})
    if compared and not compared["evals"]:
        lines.append(one_line(f"difference: no task has graded runs of both {compared['primary']} and {compared['baseline']}"))
    elif compared:
        lines += _difference_lines(summary["delta"], compared)
    lists = {"passed only with the skill": "skill_only", "passed only without the skill (check these)": "baseline_only",
             "always pass in both (they do not measure the skill)": "always_pass", "always fail in both (check the assertion or the task)": "always_fail",
             "flaky (results differ between runs)": "flaky"}
    found = {title: result.get("assertions", {}).get(key) for title, key in lists.items()}
    missing = result["not_graded"]
    found["not graded, so in no rate"] = [*missing["runs"], *missing["assertions"]]
    found["files that contradict themselves"] = result["notes"]
    for title, items in found.items():
        if items:
            lines.append(f"\n{title}:")
            lines.extend(f"  {one_line(item)}" for item in items)
    return "\n".join(lines)


def _signed(value: float, digits: int) -> str:
    return f"{round(value, digits) + 0.0:+,.{digits}f}"  # never -0


def _difference_lines(delta: dict[str, float | None], compared: dict[str, Any]) -> list[str]:
    intervals, tasks = compared["delta_ci95"], len(compared["evals"])
    means, ends = [], []
    for key, name, unit, scale, digits in (("pass_rate", "pass rate", " points", 100, 0), ("time_seconds", "time", " s", 1, 1), ("tokens", "tokens", "", 1, 0)):
        if (mean := delta[key]) is not None:
            means.append(f"{name} {_signed(mean * scale, digits)}{unit}")
        if intervals[key]:
            low, high = (_signed(end * scale, digits) for end in intervals[key])
            ends.append(f"{name} {low} to {high}{unit}")
    lines = [f"{title:<14}           {'  '.join(parts)}" for title, parts in (("difference", means), ("95% interval", ends)) if parts]
    if tasks < FEWEST:
        lines.append(f"{tasks} task{'s are' if tasks > 1 else ' is'} too few to say how far this is luck; an interval takes {FEWEST}")
    elif not intervals["pass_rate"]:
        lines.append("Every task shows the same difference in the pass rate, so no interval can be drawn from them.")
    elif intervals["pass_rate"][0] <= 0 <= intervals["pass_rate"][1]:
        lines.append("The interval of the pass rate holds 0: with these tasks the difference can be luck.")
    if compared["left_out"]:
        lines.append(f"not in the difference, run by one of them only: {', '.join(compared['left_out'])}")
    return lines
