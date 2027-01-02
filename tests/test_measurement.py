"""The measurement of the validator (validation/run.py): what it plants, breaks and compares is what it says."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from brillq_playbook import validate_skill

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / "validation" / "planted.py").is_file():
    pytest.skip("the measurement is not part of this copy", allow_module_level=True)

SKILL = """---
name: invoice-check
description: Checks invoices against orders. Use when the user asks whether an invoice is right.
---

# Check invoices

Always compare the net amount of every line of the invoice with the order before the report goes out.

## Report

1. Keep the summary under 50 words, and name the largest differences first.
2. Ask the user when a line of the order is missing.

Write one line for each difference, with the number of the order.

Send the report to the person who asked for it.

## Files

The orders lie in the folder that the user names.
"""


@pytest.fixture
def module(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "validation"))

    def load(name):
        if name not in sys.modules:
            spec = importlib.util.spec_from_file_location(name, ROOT / "validation" / f"{name}.py")
            monkeypatch.setitem(sys.modules, name, importlib.util.module_from_spec(spec))
            spec.loader.exec_module(sys.modules[name])
        return sys.modules[name]
    return load


@pytest.mark.parametrize("way,pair,code", [
    ("an instruction again, word for word", None, "repeated-text"), ("an instruction again, one word in eight changed", None, None),
    ("the opposite of an instruction", ("Always compare the net", "Never compare the net"), "contradiction"),
    ("another number for the same thing, under the same heading", ("1. Keep the summary under 50 words", "Keep the summary under 101 words"), "contradiction")])
def test_what_is_planted(tmp_path, module, way, pair, code):
    planted = module("planted")
    made = planted.plant("invoice-check", SKILL, way)
    lines = made.text.split("\n")
    stood, added = lines[made.one - 1], lines[made.other - 1]
    assert made == planted.plant("invoice-check", SKILL, way)  # the same in every run
    assert [line for at, line in enumerate(lines, 1) if at != made.other and line] == [line for line in SKILL.split("\n") if line]
    assert stood in SKILL.split("\n") and (stood.startswith(pair[0]) and added.startswith(pair[1]) if pair else set(added.split()) <= {*stood.split(), "other"})
    folder = tmp_path / "invoice-check"
    folder.mkdir()
    (folder / "SKILL.md").write_text(made.text, encoding="utf-8")
    first, second = sorted((made.one, made.other))
    told = [issue.code for issue in validate_skill(folder).issues if issue.line == second and f"line {first}" in issue.message]
    assert code is None or told == [code]


def test_a_skill_without_a_place_for_it(module):
    planted = module("planted")
    for way in planted.WAYS:
        assert planted.plant("a", "---\nname: a\ndescription: B.\n---\n\n# A\n\n| a | b |\n", way) is None


def test_every_change_breaks_the_rule_that_it_names(tmp_path, module):
    pytest.importorskip("yaml")
    rules = module("specification")
    own = rules.draft("invoice-check", SKILL)
    assert rules.broken_rules(own.folder, own.text()) == set()
    for what, (rule, change) in rules.BREAK.items():
        made = change(own)
        folder, text = (made.folder, made.text()) if isinstance(made, rules.Draft) else (own.folder, made)
        assert rules.broken_rules(folder, text) == {rule}, what
    for what, change in rules.KEEP.items():
        made = change(own)
        folder, text = (made.folder, made.text()) if isinstance(made, rules.Draft) else (own.folder, made)
        assert rules.broken_rules(folder, text) == set(), what


def test_random_front_matters_are_read_as_a_parser_reads_them(module):
    pytest.importorskip("yaml")
    front = module("front_matter")
    counts = front.compare((99, 500))
    assert sum(counts.values()) == 500 and set(counts) <= {front.SAME, front.BOTH, front.LISTS, front.OURS_UNUSUAL}
    assert set("\u00a0\u3000\u0085\u2028\x1b") < set(front.DAMAGE)  # odd spaces, ends of a line for some parsers only, a control character


def test_what_counts_as_a_report_about_a_rule(tmp_path, module):
    pytest.importorskip("yaml")
    validators = module("validators")
    folder = tmp_path / "invoice"
    folder.mkdir()
    (folder / "SKILL.md").write_text(SKILL.replace("Use when the user asks whether an invoice is right", "Writes a report about the differences"), encoding="utf-8")
    assert [(said.level, said.rule, said.code) for said in validators.from_issues(validate_skill(folder).issues)] == [
        ("error", True, "name-folder"), ("warning", False, "description-trigger")]
    assert [validators.about_a_rule(code, message) for code, message in (
        ("frontmatter.field.ecosystem", "Field 'license' is not in the spec"), ("frontmatter.field.ecosystem", "Field 'homepage' is not in the spec"),
        ("frontmatter.name.reserved-word", ""), ("frontmatter.name.type", ""), ("parse.error", ""), ("description.quality-score", ""))] == [False, True, False, True, True, False]
