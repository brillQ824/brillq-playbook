"""Draws the measured figures for the README, from results.json: docs/measured-*.svg about the validator and docs/agents-*.svg
about agents with and without the skills, each also as a narrow one for phones.

    python validation/picture.py

The library has to be installed (pip install -e .). A test compares the pictures in docs with what this file draws.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import NamedTuple

from brillq_playbook._stage import Stage, text_width, wrap

ROOT = Path(__file__).resolve().parent.parent
RESULTS = json.loads((ROOT / "validation" / "results.json").read_text(encoding="utf-8"))


class Bar(NamedTuple):
    """A share in percent with its 95% confidence interval. The bars of others, for comparison, are grey."""

    label: str
    percent: float
    low: float
    high: float
    own: bool = True


class Group(NamedTuple):
    title: str
    about: str
    bars: list[Bar]


class Sheet(NamedTuple):
    """All that one picture says."""

    verdict: str
    marked: str
    whose: str
    groups: list[Group]
    weak: str
    missed: str
    source: str


def share(hits: int, cases: int) -> tuple[float, float, float]:
    """So many hits among so many cases, in percent, with the interval by Wilson's formula."""
    z, part = 1.959964, hits / cases
    middle, spread = part + z * z / (2 * cases), z * math.sqrt(part * (1 - part) / cases + z * z / (4 * cases * cases))
    low, high = (100 * (middle + side * spread) / (1 + z * z / cases) for side in (-1, 1))
    return 100 * part, max(0.0, low), min(100.0, high)


NAME, OWN, REFERENCE = "Playbook", "brillQ Playbook", "skills-ref"
PUBLIC, RULES, READ = RESULTS["public skills"]["all public skills"], RESULTS["one rule at a time"], RESULTS["findings read by hand"]
TOOLS, BROKEN, SOUND = PUBLIC["validators"], PUBLIC["break a rule"], PUBLIC["keep every rule"]
ANOTHER = PUBLIC["break another rule than an unknown field"]
SAMPLE = READ["a sample of all errors and warnings"]
UNSEEN = READ["all errors and warnings in the collections of the community, before anything was learned from them"]
LABELS = {OWN: OWN, REFERENCE: "skills-ref, the reference tool", "SkillEvaluator": "SkillEvaluator, without a model"}


def compared(figure: str, cases: int) -> list[Bar]:
    """A bar for every validator, its own one first and then the best of the others."""
    order = sorted(TOOLS, key=lambda tool: (tool != OWN, -TOOLS[tool][figure]))
    return [Bar(LABELS.get(tool, tool), *share(TOOLS[tool][figure], cases), own=tool == OWN) for tool in order]


MISTAKES = "skills that keep every rule, reported"
SILENT = [tool for tool in TOOLS if tool != OWN and not TOOLS[tool][MISTAKES]]
LOUDEST = max(TOOLS, key=lambda tool: TOOLS[tool][MISTAKES])

GROUPS = [
    Group("Skills that break a rule found", f"{BROKEN} of {PUBLIC['skills']:,} public ones", compared("found", BROKEN)),
    Group("Found when unknown fields do not count", f"{ANOTHER} skills that break another rule",
          compared("found, of those that break another rule than an unknown field", ANOTHER)[:3]),
    Group("Sound skills reported by mistake", f"{SOUND:,} public ones that keep every rule", [
        Bar(OWN, *share(TOOLS[OWN][MISTAKES], SOUND)),
        Bar(" and ".join(SILENT), *share(0, SOUND), own=False),
        Bar(LOUDEST, *share(TOOLS[LOUDEST][MISTAKES], SOUND), own=False),
    ]),
    Group("Its other reports that are true", "read by hand", [
        Bar(f"in unseen skills (all {UNSEEN['read']})", *share(UNSEEN["true"], UNSEEN["read"])),
        Bar(f"in official skills ({SAMPLE['read']} of {SAMPLE['findings']})", *share(SAMPLE["true"], SAMPLE["read"])),
    ]),
]
MARKED = f"{TOOLS[OWN]['found']} of {BROKEN} public skills"
VERDICT = f"{MARKED} that break a rule are found."
WHOSE = (f"The skills come from {sum(part['repositories'] for part in RESULTS['data'].values())} public collections, by Anthropic, AWS, Google, "
         "Microsoft, NVIDIA, OpenAI, the community and others.")
WEAK = "Mostly missed:"
REWORDED = RESULTS["planted instructions"]["an instruction again, one word in eight changed"]
MISSED = f"an instruction said again with one word in eight changed, {REWORDED['told']} of {REWORDED['skills']} found."
SOURCE = "Rules: Agent Skills, in our plain reading. Of the other validators even a note counts as found. Measured by brillQ."
MEASURED = Sheet(VERDICT, MARKED, WHOSE, GROUPS, WEAK, MISSED, SOURCE)

AGENTS = RESULTS["agents with and without the skills of this package"]
SHORT, FULL = AGENTS["requests that do not say everything"], AGENTS["tasks that name every requirement"]
LEFT_OUT, ASKED_FOR = list(SHORT["all models"])[:2]
MAKERS = {"gemma-4-e4b": "Google", "gpt-oss-20b": "OpenAI", "granite-4.2-8b": "IBM", "ministral-3-8b": "Mistral AI", "qwen-3.5-9b": "Alibaba"}


def with_and_without(experiment: dict, measure: str) -> list[Bar]:
    """The share with the skill and without it, in percent, each with its interval."""
    found = experiment["all models"][measure]
    return [Bar(label, *(100 * value for value in (found[arm]["value"], *found[arm]["interval"])), own=arm == "with")
            for label, arm in (("with the skill", "with"), ("without it", "without"))]


def more(experiment: dict) -> str:
    """How much more the tokens of a task cost with the skill, or less."""
    change = round(100 * experiment["all models"]["cost of a task"]["difference"]["value"])
    return f"{abs(change)}% {'more' if change > 0 else 'less'}"


DIFFERENCE = SHORT["all models"][LEFT_OUT]["difference"]
GAINED, LOW, HIGH = (100 * points for points in (DIFFERENCE["value"], *DIFFERENCE["interval"]))
BUILT_IN = [round(100 * SHORT["all models"][LEFT_OUT][arm]["value"]) for arm in ("with", "without")]
SKILLS = Sheet(
    f"With the skill, agents build in {BUILT_IN[0]}% of what a request leaves out, without it {BUILT_IN[1]}%.", f"agents build in {BUILT_IN[0]}%",
    f"Agents of {len(SHORT['models'])} open models did {SHORT['tasks']} short requests and {FULL['tasks']} long tasks, each {SHORT['runs of each']} times with the skill for it and without.", [
        Group("What the request leaves out", f"{SHORT['requirements that the requests do not name']} requirements in {SHORT['tasks']} short requests, mean of the runs", with_and_without(SHORT, LEFT_OUT)),
        Group("What the request asks for", f"{SHORT['requirements'] - SHORT['requirements that the requests do not name']} requirements in the same requests, mean of the runs", with_and_without(SHORT, ASKED_FOR)),
        Group("When the task names everything", f"{FULL['requirements']} requirements in {FULL['tasks']} long tasks, mean of the runs", with_and_without(FULL, "requirements met")),
    ], "Could still be chance:" if LOW <= 0 <= HIGH else "Larger than chance:",
    f"the {GAINED:.1f} points at the top, somewhere between {LOW:+.1f} and {HIGH:+.1f}. And the tokens of a short request cost {more(SHORT)} with the skill, those of a long task {more(FULL)}.",
    "Requests, tasks and checks by brillQ. Models by " + ", ".join(MAKERS[model] for model in SHORT["models"][:-1]) + f" and {MAKERS[SHORT['models'][-1]]}. Measured by brillQ.")


def _bar(stage: Stage, bar: Bar, left: float, full: float, y: float, at: float) -> None:
    """A bar with its confidence interval and its figure."""
    colour, paint = ("ink", "mark") if bar.own else ("soft", "faint")
    stage.line((left, y), (left + full, y), "faint", 1.4, at)
    width = full * bar.percent / 100
    if width > 30:
        stage.highlight(left + 4, y - 12, width - 8, 24, paint, at + 0.2)
    elif width:
        stage.area([(left, y - 12), (left + width, y - 12), (left + width, y + 12), (left, y + 12)], paint, at + 0.2)
    stage.path(f"M{left + full * bar.low / 100:.1f} {y:.1f}H{left + full * bar.high / 100:.1f}", colour, 2.2, at + 0.6, 0.3)
    for edge in (bar.low, bar.high):
        stage.path(f"M{left + full * edge / 100:.1f} {y - 6:.1f}v12", colour, 2.2, at + 0.8, 0.1)
    stage.text(left + full + 24, y + 8, f"{bar.percent:.1f}%", 24 if bar.own else 21, colour=colour, at=at + 0.7)


def draw(phone: bool = False, sheet: Sheet = MEASURED) -> Stage:
    """The verdict in large type, then a bar for every figure with its confidence interval. The picture for phones is
    half as wide: every label stands above its bar, so that the type stays large enough to read."""
    room, left, full = (520, 60.0, 400.0) if phone else (1080, 470.0, 530.0)
    stage = Stage(room + 120, 0, f"{NAME}: {sheet.verdict}", describe(sheet))
    y = stage.heading(NAME, sheet.verdict, sheet.marked, "" if phone else sheet.whose, limit=room) + 46
    if phone:
        for line in wrap(sheet.whose, room, 19, lines=9):
            stage.text(60, y - 34, line, 19, colour="soft", at=0.3)
            y += 26
        y += 6
    at = 0.5
    for group in sheet.groups:
        stage.text(60, y, group.title, 24, at=at)
        if phone:
            for line in wrap(group.about, room, 19, lines=9):
                y += 26
                stage.text(60, y, line, 19, colour="soft", at=at)
        else:
            stage.text(60 + text_width(group.title, 24) + 14, y, group.about, 17, colour="soft", at=at)
        y += 40
        for bar in group.bars:
            colour = "ink" if bar.own else "soft"
            if phone:
                stage.text(60, y, bar.label, 19, colour=colour, at=at)
                y += 27
            else:
                stage.text(left - 18, y + 7, bar.label, 19, colour=colour, anchor="end", at=at)
            _bar(stage, bar, left, full, y, at)
            y, at = y + 42, at + 0.22
        y += 32 if not phone else 22
    stage.line((60, y - 24), (60 + room, y - 24), "faint", 1.4, at)
    margin = 60 + text_width(sheet.weak, 29, "hand") + 12
    stage.text(60, y + 14, sheet.weak, 29, "hand", "red", at=at + 0.2)
    for line in wrap(sheet.missed, 60 + room - margin, 29, "hand", lines=9):
        stage.text(margin, y + 14, line, 29, "hand", at=at + 0.3)
        y += 32
    size = 19 if phone else 16
    y += 8 if phone else 0
    for line in wrap(f"{sheet.source} The thin lines are 95% confidence intervals.", room, size, lines=9):
        stage.text(60, y + 18, line, size, colour="soft", at=at + 0.4)
        y += 26
    stage.height = round(y + 24)
    return stage


def describe(sheet: Sheet = MEASURED) -> str:
    """The figures in words, for people who do not see the picture."""
    return " ".join(f"{group.title} ({group.about}): " + ", ".join(f"{bar.label} {bar.percent:.1f}%" for bar in group.bars) + "."
                    for group in sheet.groups) + f" {sheet.weak} {sheet.missed}"


PICTURES = {"measured": (False, MEASURED), "measured-phone": (True, MEASURED), "agents": (False, SKILLS), "agents-phone": (True, SKILLS)}


if __name__ == "__main__":
    for theme in ("light", "dark"):
        for name, (phone, sheet) in PICTURES.items():
            (ROOT / "docs" / f"{name}-{theme}.svg").write_text(draw(phone, sheet).svg(theme), encoding="utf-8", newline="\n")
    for sheet in (MEASURED, SKILLS):
        print(f"{sheet.verdict} {describe(sheet)}")
