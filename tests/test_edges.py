"""Skill folders, runs and front matter at the edge: nothing found, things left behind, links that lead nowhere."""

import json
import os
import shutil
import time
from pathlib import Path

import pytest
from test_install_validate_benchmark import codes, link, make_skill
from test_report import check

from brillq_playbook import bundled, collect, install, parse, summarize, validate_skill, visual
from brillq_playbook import install as install_function
from brillq_playbook.benchmark import to_text
from brillq_playbook.cli import main
from brillq_playbook.install import bundled_root, target_dir, tree_hashes
from brillq_playbook.validate import MAX_FILE, find_skills


def run(folder: Path, task: str, config: str, passed: list[bool], **timing) -> None:
    where = folder / task / config
    where.mkdir(parents=True)
    results = [{"text": f"check {i}", "passed": value} for i, value in enumerate(passed)]
    (where / "grading.json").write_text(json.dumps({"assertion_results": results}), encoding="utf-8")
    if timing:
        (where / "timing.json").write_text(json.dumps(timing), encoding="utf-8")


# benchmark -----------------------------------------------------------------------------------

def test_times_and_tokens_are_shown_only_where_they_were_recorded(tmp_path):
    run(tmp_path, "one", "with_skill", [True, True], total_duration_seconds=3.0)
    run(tmp_path, "one", "without_skill", [True, False], duration_ms=5000)
    timed = to_text(summarize(collect(tmp_path)))
    assert "time 3.0 s" in timed and "time -2.0 s" in timed and "tokens" not in timed
    run(tmp_path, "two", "with_skill", [True], total_tokens=900)
    run(tmp_path, "two", "without_skill", [True], total_tokens=1000)
    assert "tokens -100" in to_text(summarize(collect(tmp_path)))


def test_a_configuration_is_not_compared_with_itself(tmp_path):
    run(tmp_path, "one", "with_skill", [True])
    run(tmp_path, "one", "without_skill", [True])
    runs = collect(tmp_path)
    assert "time" not in to_text(summarize(runs)) and "pass rate +0 points" in to_text(summarize(runs))
    with pytest.raises(ValueError, match="cannot be compared with itself"):
        summarize(runs, "with_skill", "with_skill")


# installer -----------------------------------------------------------------------------------

def test_the_skills_come_from_the_installed_package_when_it_holds_them(tmp_path, monkeypatch):
    module = __import__("sys").modules["brillq_playbook.install"]
    assert (bundled_root() / "brillq-agent-architecture" / "SKILL.md").is_file()
    make_skill(tmp_path / "skills", "brillq-agent-architecture")
    monkeypatch.setattr(module, "files", lambda package: tmp_path)
    assert bundled_root() == tmp_path / "skills" and [s.name for s in bundled()] == ["brillq-agent-architecture"]
    monkeypatch.setattr(module, "files", lambda package: tmp_path / "nowhere")
    assert bundled_root() == Path(module.__file__).resolve().parents[2] / "skills"


def test_a_client_that_is_not_known():
    with pytest.raises(ValueError, match="unknown client 'other'"):
        target_dir("other")


def test_files_that_are_not_text_are_compared_byte_by_byte(tmp_path):
    folder = make_skill(tmp_path)
    (folder / "picture.png").write_bytes(b"\x89PNG\r\n\x00")
    first = tree_hashes(folder)
    (folder / "picture.png").write_bytes(b"\x89PNG\n\x00")
    assert first["picture.png"] != tree_hashes(folder)["picture.png"] and first["SKILL.md"] == tree_hashes(folder)["SKILL.md"]


def test_working_folders_of_a_killed_process_are_cleared_after_a_day(tmp_path, monkeypatch):
    with monkeypatch.context() as killed:
        killed.setattr(shutil, "rmtree", lambda *_, **__: None)  # an install that is killed clears nothing away
        install_function(bundled()[:1], tmp_path, "0.1.0")
    [old] = tmp_path.glob(".brillq-playbook-*")
    install_function(bundled()[1:2], tmp_path, "0.1.0")
    assert old.exists()
    os.utime(old, (time.time() - 90000,) * 2)
    install_function(bundled()[2:3], tmp_path, "0.1.0")
    assert not old.exists() and not list(tmp_path.glob(".brillq-playbook-*"))


def test_installing_never_deletes_a_folder_of_the_user(tmp_path):
    """The promise of the README, also for a folder with a name like those that an install works in."""
    mine = [tmp_path / name for name in (".brillq-playbook-notes", ".brillq-playbook-abcdefgh", "brillq-playbook-x", bundled()[0].name)]
    for folder in mine:
        folder.mkdir()
        (folder / "notes.md").write_text("mine", encoding="utf-8")
        os.utime(folder, (time.time() - 90000,) * 2)
    results = install_function(bundled(), tmp_path, "0.1.0")
    assert results[0].status == "skipped" and all((folder / "notes.md").read_text(encoding="utf-8") == "mine" for folder in mine)
    [replaced] = install_function(bundled()[:1], tmp_path, "0.1.0", force=True)
    assert replaced.backup and (replaced.backup / "notes.md").read_text(encoding="utf-8") == "mine"


def test_a_folder_that_cannot_be_moved_stays_and_leaves_no_copy(tmp_path, monkeypatch):
    target, skill = tmp_path / "skills", bundled()[0]
    (target / skill.name).mkdir(parents=True)
    (target / skill.name / "notes.md").write_text("mine", encoding="utf-8")
    real = os.rename

    def refused(source, dest, **options):
        if Path(source).name == skill.name:
            raise PermissionError(13, "Permission denied", str(source))
        real(source, dest, **options)

    monkeypatch.setattr(os, "rename", refused)
    with pytest.raises(PermissionError):
        install_function([skill], target, "0.1.0", force=True)
    assert [path.name for path in (target / skill.name).iterdir()] == ["notes.md"] and not list(tmp_path.glob(".skill-backups/*"))


def test_a_first_install_that_fails_leaves_nothing(tmp_path, monkeypatch):
    def fail(source, dest):
        raise OSError(5, "Input/output error")

    monkeypatch.setattr(os, "rename", fail)
    with pytest.raises(OSError, match="Input/output"):
        install(bundled()[:1], tmp_path, "0.1.0")
    assert not [p for p in tmp_path.iterdir() if p.is_dir()]


# validator -----------------------------------------------------------------------------------

def test_the_search_for_skills_stops_at_a_depth_and_skips_hidden_folders(tmp_path):
    make_skill(tmp_path / "a" / "b", "near")
    make_skill(tmp_path / "a" / "b" / "c" / "d" / "e" / "f", "far")
    make_skill(tmp_path / ".hidden", "secret")
    make_skill(tmp_path / ".claude" / "skills", "client")
    make_skill(tmp_path / "node_modules", "vendored")
    (tmp_path / "file.txt").write_text("x", encoding="utf-8")
    assert {p.name for p in find_skills([tmp_path])} == {"near", "client"}
    assert find_skills([tmp_path / "nowhere"]) == []


def test_no_skills_in_a_folder(tmp_path, capsys):
    assert main(["validate", str(tmp_path)]) == 2
    assert "no skills found" in capsys.readouterr().err


def test_what_a_skill_mentions_and_what_lies_in_it(tmp_path):
    body = ("Run `python -m scripts.check` and [Title](URL), see [a](references/a.md), [b](references/gone.md)\n"
            "and [b again](references/gone.md).\n")
    folder = make_skill(tmp_path, body=body)
    for name, text in (("scripts/check.py", "x = 1\n"), ("references/a.md", "[site](https://example.org) and [b](nothing.md)\n"),
                       ("scripts/__pycache__/check.pyc", "x"), ("assets/list.txt", "x")):
        (folder / name).parent.mkdir(exist_ok=True)
        (folder / name).write_text(text, encoding="utf-8")
    issues = validate_skill(folder).issues
    assert [i.code for i in issues if i.code == "missing-file"] == ["missing-file"]
    assert {i.file for i in issues if i.code == "unreferenced-file"} == {"assets/list.txt"}
    assert "nested-reference" not in {i.code for i in issues}


def test_large_files_and_links_out_of_the_folder(tmp_path):
    folder = make_skill(tmp_path)
    (folder / "assets").mkdir()
    with (folder / "assets" / "data.bin").open("wb") as handle:
        handle.truncate(MAX_FILE + 1)
    assert "large-file" in codes(folder)
    (tmp_path / "outside.txt").write_text("x", encoding="utf-8")
    link(tmp_path / "outside.txt", folder / "outside.txt")
    link(folder / "SKILL.md", folder / "inside.md")
    found = [i for i in validate_skill(folder).issues if i.code.startswith("symlink")]
    assert [(i.code, i.file) for i in found] == [("symlink-outside", "outside.txt")]


def test_files_outside_the_skill_are_never_read(tmp_path):
    private = tmp_path / "private.txt"
    private.write_text("---\nname: private\ndescription: the launch code\n---\nthe launch code is 4711\n", encoding="utf-8")
    folder = make_skill(tmp_path)
    (folder / "evals").mkdir()
    link(private, folder / "evals" / "evals.json")
    assert "symlink-outside" in codes(folder) and "evals-json" not in codes(folder)
    (folder / "SKILL.md").unlink()
    link(private, folder / "SKILL.md")
    report = validate_skill(folder)
    assert not report.ok and report.name is None and [i.code for i in report.issues] == ["symlink-outside"]
    said = "".join(str(i) for i in report.issues) + visual.html([report]) + visual.draw([report]).svg()
    assert "launch" not in said and "4711" not in said


def test_a_file_made_to_be_slow_is_checked_as_fast_as_any_other(tmp_path):
    began = time.process_time()
    for number, unit in enumerate(("[x](", "![", "a-", "1-", "[x](a ")):
        validate_skill(make_skill(tmp_path / str(number), body=unit * (40_000 // len(unit))))
    validate_skill(make_skill(tmp_path / "path", body="references/" + "a/" * 100_000 + "b.md"))
    assert time.process_time() - began < 30  # minutes when the time grows with the square of the length


def test_test_cases_that_need_files_from_elsewhere(tmp_path):
    folder = make_skill(tmp_path)
    (folder / "evals").mkdir()
    (folder / "evals" / "evals.json").write_text(json.dumps({"evals": [
        {"id": 1, "prompt": "p", "expected_output": "e", "files": ["../secret.txt", "gone.txt", "SKILL.md"], "assertions": ["a"]}]}), encoding="utf-8")
    assert {"evals-file-outside", "evals-file"} <= codes(folder)


# front matter --------------------------------------------------------------------------------

def test_folded_text_and_keys_after_a_block():
    text = '---\nname: a\ndescription: "one\n  two\n\n  three \\\n  four"\nmetadata:\n  # a remark\n  k: v\nlicense: |\n  first\n  second\ncompatibility: x\n---\nbody\n'
    data = parse(text).data
    assert data["description"] == "one two\nthree four" and data["metadata"] == {"k": "v"}
    assert data["license"] == "first\nsecond\n" and data["compatibility"] == "x"


# pictures ------------------------------------------------------------------------------------

def test_pictures_of_weak_missing_and_very_broken_skills(tmp_path):
    weak = validate_skill(make_skill(tmp_path / "w", description="Checks invoices."))
    assert weak.ok and weak.count("warning")
    empty = tmp_path / "nothing"
    empty.mkdir()
    lines = "\n".join(f"See [f{i}](references/f{i}.md)." for i in range(14))
    broken = validate_skill(make_skill(tmp_path / "b", body=lines + "\n"))
    assert broken.count("error") == 14
    for reports, words in (([weak], "could be better"), ([validate_skill(empty)], "may never load"), ([broken, weak], "may never load")):
        stage = visual.draw(reports)
        check(stage, visual.html(reports))
        assert words in stage.svg("light")


def test_remarks_next_to_the_page(tmp_path):
    make_skill(tmp_path, "other")
    folder = make_skill(tmp_path, body="[a](../other/SKILL.md)\n[b](../gone/SKILL.md)\n[c](c.md)\n", description="Compares each invoice with the purchase orders of the company.\nallowed-tools: Read, Grep")
    drawn = visual.draw([validate_skill(folder)]).svg("light")
    for remark in ("does not say when to use it", "spaces, not commas", "outside the skill folder", "leads nowhere", "c.md is not there"):
        assert remark in drawn, remark
