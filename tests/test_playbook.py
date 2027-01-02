from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path

import pytest

from brillq_playbook import (
    bundled,
    collect,
    get,
    install,
    parse,
    status,
    summarize,
    validate,
    validate_skill,
)
from brillq_playbook.cli import main

GOOD = """---
name: {name}
description: Checks invoices against purchase orders and flags mismatches. Use when invoices arrive or when a payment is about to be approved.
license: Apache-2.0
metadata:
  author: example
  version: "1.0"
---

# Invoice checks

Read [the rules](references/RULES.md) and run `scripts/check.py`.
"""


def make_skill(root: Path, name: str = "invoice-checks", text: str | None = None) -> Path:
    folder = root / name
    (folder / "references").mkdir(parents=True)
    (folder / "scripts").mkdir()
    (folder / "SKILL.md").write_text((text or GOOD).format(name=name), encoding="utf-8")
    (folder / "references" / "RULES.md").write_text("Rules.\n", encoding="utf-8")
    (folder / "scripts" / "check.py").write_text("print('ok')\n", encoding="utf-8")
    return folder


def codes(report) -> set[str]:
    return {issue.code for issue in report.issues}


def test_front_matter_subset():
    parsed = parse(GOOD.format(name="x"))
    assert parsed.data["metadata"] == {"author": "example", "version": "1.0"}
    assert parsed.body.strip().startswith("# Invoice checks") and not parsed.problems
    colon = parse("---\nname: x\ndescription: Use when: always\n---\nbody")
    assert any("': '" in message for _, message in colon.problems)
    comment = parse("---\nname: x\ndescription: Item #3 matters\n---\n")
    assert comment.data["description"] == "Item" and comment.notes
    block = parse("---\nname: x\ndescription: >\n  one\n  two\n---\n")
    assert block.data["description"] == "one two\n"
    quoted = parse('---\nname: x\ndescription: "a \\"b\\" \\u00e9\n  c"\n---\n')
    assert quoted.data["description"] == 'a "b" \u00e9 c'
    assert parse("---\nname: a\nname: b\n---\n").problems
    assert parse("no front matter").problems
    number = parse("---\nname: x\nmetadata:\n  version: 1.0\n---\n")
    assert number.notes


def test_bundled_skills_are_clean():
    skills = bundled()
    assert len(skills) == 10
    reports = validate([skills[0].path.parent])
    assert len(reports) == 10
    for report in reports:
        assert report.ok, report.issues
        assert not [i for i in report.issues if i.level != "info"], report.issues
        assert 1_150 <= report.tokens < 2_350  # "About 1,200 to 2,300 tokens each" in the README
    assert get("brillq-agent-tools").path.name == "brillq-agent-tools"


def test_good_skill_passes(tmp_path):
    report = validate_skill(make_skill(tmp_path))
    assert report.ok and report.name == "invoice-checks"
    assert not [i for i in report.issues if i.level in ("error", "warning")], report.issues


def test_problems_are_found(tmp_path):
    text = """---
name: Invoice_Checks
description: Helps.
version: 2
---

See [missing](references/NOPE.md), [outside](../secret.md) and `scripts/gone.sh`.
""" + "line\n" * 520
    folder = make_skill(tmp_path, "invoice-checks", text)
    (folder / "references" / "EXTRA.md").write_text("See [rules](RULES.md).\n", encoding="utf-8")
    (folder / "assets").mkdir()
    (folder / "assets" / "tool").write_bytes(b"\x7fELF" + b"\0" * 20)
    (folder / "evals").mkdir()
    (folder / "evals" / "evals.json").write_text(json.dumps({"skill_name": "other", "evals": [
        {"id": 1, "prompt": "", "files": ["evals/files/none.csv"], "assertions": [""]},
        {"id": 1, "prompt": "ok", "expected_output": "x"}]}), encoding="utf-8")
    if hasattr(os, "symlink"):
        with contextlib.suppress(OSError):
            os.symlink(tmp_path, folder / "link")
    report = validate_skill(folder)
    found = codes(report)
    assert not report.ok
    assert {"name-case", "name-characters", "name-folder", "description-short", "description-trigger",
            "unknown-field", "missing-file", "path-outside", "long-body", "binary-executable",
            "unreferenced-file", "evals-skill-name", "evals-id", "evals-prompt", "evals-file",
            "evals-assertions"} <= found, found
    if (folder / "link").is_symlink():
        assert "symlink-outside" in found


def test_nested_reference_and_name_clash(tmp_path):
    first = make_skill(tmp_path / "a")
    (first / "references" / "RULES.md").write_text("Also read [more](MORE.md).\n", encoding="utf-8")
    (first / "references" / "MORE.md").write_text("More.\n", encoding="utf-8")
    make_skill(tmp_path / "b")
    reports = validate([tmp_path])
    assert len(reports) == 2
    assert all("name-clash" in codes(r) for r in reports)
    assert "nested-reference" in codes(reports[0])


def test_install_status_and_protection(tmp_path):
    skills = bundled()[:2]
    target = tmp_path / ".agents" / "skills"
    assert [r.status for r in install(skills, target, "0.1.0")] == ["installed", "installed"]
    assert [r.status for r in install(skills, target, "0.1.0")] == ["up to date", "up to date"]
    assert [r.status for r in status(skills, target, "0.1.0")] == ["up to date", "up to date"]
    edited = target / skills[0].name / "SKILL.md"
    edited.write_text(edited.read_text(encoding="utf-8") + "\nMy note.\n", encoding="utf-8")
    assert status(skills, target, "0.1.0")[0].status == "changed locally"
    result = install(skills, target, "0.1.0")[0]
    assert result.status == "skipped" and "My note." in edited.read_text(encoding="utf-8")
    replaced = install(skills, target, "0.1.0", force=True)[0]
    assert replaced.status == "replaced" and replaced.backup and replaced.backup.exists()
    assert "My note." in (replaced.backup / "SKILL.md").read_text(encoding="utf-8")
    assert replaced.backup.parent.parent == target.parent      # backups stay outside the skills folder
    foreign = target / skills[1].name
    (foreign / "extra.txt").write_text("x", encoding="utf-8")
    manifest = target / ".brillq-playbook.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    del data["skills"][skills[1].name]
    manifest.write_text(json.dumps(data), encoding="utf-8")
    assert status(skills, target, "0.1.0")[1].status == "not from this package"
    assert install(skills, target, "0.1.0")[1].status == "skipped"


def test_update_of_unchanged_older_install(tmp_path):
    skill = bundled()[0]
    target = tmp_path / "skills"
    install([skill], target, "0.0.9")
    old_file = target / skill.name / "SKILL.md"
    old_file.write_text("old version\n", encoding="utf-8")
    manifest = target / ".brillq-playbook.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    from brillq_playbook.install import tree_hashes

    data["skills"][skill.name]["files"] = tree_hashes(target / skill.name)
    manifest.write_text(json.dumps(data), encoding="utf-8")
    assert status([skill], target, "0.1.0")[0].status == "older version"
    result = install([skill], target, "0.1.0")[0]
    assert result.status == "updated"
    assert old_file.read_text(encoding="utf-8") == (skill.path / "SKILL.md").read_text(encoding="utf-8")


def write_run(folder: Path, results: list[bool], tokens: int, ms: int) -> None:
    folder.mkdir(parents=True)
    texts = ["has a chart", "labels axes", "uses revenue"]
    grading = {"assertion_results": [{"text": t, "passed": p, "evidence": "x"} for t, p in zip(texts, results)]}
    (folder / "grading.json").write_text(json.dumps(grading), encoding="utf-8")
    (folder / "timing.json").write_text(json.dumps({"total_tokens": tokens, "duration_ms": ms}), encoding="utf-8")


def test_benchmark(tmp_path):
    iteration = tmp_path / "iteration-1"
    write_run(iteration / "eval-a" / "with_skill" / "run-1", [True, True, True], 3000, 40000)
    write_run(iteration / "eval-a" / "with_skill" / "run-2", [True, False, True], 3200, 44000)
    write_run(iteration / "eval-a" / "without_skill" / "run-1", [True, False, False], 2000, 30000)
    write_run(iteration / "eval-a" / "without_skill" / "run-2", [True, False, False], 2100, 31000)
    write_run(iteration / "eval-b" / "with_skill", [True, True, False], 2800, 38000)
    write_run(iteration / "eval-b" / "without_skill", [True, True, False], 1900, 29000)
    result = summarize(collect(iteration))
    summary = result["run_summary"]
    assert summary["with_skill"]["runs"] == 3 and summary["without_skill"]["runs"] == 3
    assert summary["with_skill"]["pass_rate"]["mean"] == pytest.approx(7 / 9, abs=1e-3)
    assert summary["delta"]["pass_rate"] == pytest.approx(7 / 9 - 4 / 9, abs=1e-3)
    assert summary["delta"]["tokens"] > 0
    groups = result["assertions"]
    assert "eval-a: uses revenue" in groups["skill_only"]
    assert "eval-a: labels axes" in groups["flaky"]
    assert "eval-b: has a chart" in groups["always_pass"]
    assert "eval-b: uses revenue" in groups["always_fail"]


def test_cli(tmp_path, capsys, monkeypatch):
    assert main(["list"]) == 0
    assert "brillq-agent-architecture" in capsys.readouterr().out
    assert main(["show", "brillq-agent-evals", "--file", "evals/evals.json"]) == 0
    assert json.loads(capsys.readouterr().out)["skill_name"] == "brillq-agent-evals"
    assert main(["show", "no-such-skill"]) == 2
    capsys.readouterr()
    monkeypatch.chdir(tmp_path)
    assert main(["install", "--dry-run"]) == 0
    assert not (tmp_path / ".agents").exists()
    assert main(["install", "brillq-agent-tools", "--client", "claude"]) == 0
    assert (tmp_path / ".claude" / "skills" / "brillq-agent-tools" / "SKILL.md").exists()
    assert main(["status", "--client", "claude"]) == 0
    assert "up to date" in capsys.readouterr().out
    assert main(["validate"]) == 0
    assert "10 skills, 0 errors, 0 warnings" in capsys.readouterr().out
    bad = make_skill(tmp_path / "bad", "bad-skill", "---\nname: wrong\ndescription: x\n---\n")
    assert main(["validate", str(bad), "--json"]) == 1
    assert json.loads(capsys.readouterr().out)[0]["ok"] is False
    iteration = tmp_path / "ws" / "iteration-1"
    write_run(iteration / "eval-a" / "with_skill", [True, True, True], 3000, 40000)
    write_run(iteration / "eval-a" / "without_skill", [True, False, False], 2000, 30000)
    assert main(["benchmark", str(iteration)]) == 0
    assert "passed only with the skill" in capsys.readouterr().out
    assert json.loads((iteration / "benchmark.json").read_text(encoding="utf-8"))["run_summary"]["delta"]["pass_rate"] > 0
