"""The experiment with agents (validation/agents.py): its tasks are complete, and it reads replies correctly.

That every solution passes the checks of its task is tested by the workflow "Validation".
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import json
import re
import subprocess
import sys
import threading
import time
import types
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if not (ROOT / "validation" / "agents.py").is_file():
    pytest.skip("the experiment is not part of the source archive", allow_module_level=True)


def script(name):
    """A module of the folder validation/, which is not a package."""
    spec = importlib.util.spec_from_file_location(name, ROOT / "validation" / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


agents, effect, open_models = script("agents"), script("effect"), script("open_models")
FINAL, TRIAL, SHORT = agents.tasks(), agents.tasks(agents.TRIAL), agents.tasks(agents.SHORT)
FENCE = "```"


def test_every_skill_has_three_tasks_two_short_requests_and_one_for_trying_out():
    skills = sorted(path.parent.name for path in (ROOT / "skills").glob("*/SKILL.md"))
    assert len(skills) == 10
    assert sorted(task.skill for task in FINAL) == sorted(skills * 3)
    assert sorted(task.skill for task in SHORT) == sorted(skills * 2)
    assert sorted(task.skill for task in TRIAL) == skills


@pytest.mark.parametrize("task", FINAL + SHORT + TRIAL, ids=lambda task: task.name)
def test_a_task_is_complete(task):
    assert task.brief and task.files and task.solution
    assert len(task.checks) >= 4 and all(task.checks.values()), "a check without the requirement that it checks"
    assert "brillq" not in (task.opening + "".join(task.checks.values())).lower(), "the task must not name what is to be tested"
    for name, text in task.solution.items():
        if name.endswith(".py"):
            modules = {alias.name for node in ast.walk(ast.parse(text)) if isinstance(node, ast.Import) for alias in node.names}
            modules |= {node.module or "" for node in ast.walk(ast.parse(text)) if isinstance(node, ast.ImportFrom)}
            assert not any(module.startswith("brillq") for module in modules)


@pytest.mark.parametrize("task", SHORT, ids=lambda task: task.name)
def test_a_request_is_short_and_has_both_kinds_of_checks(task):
    assert 50 <= len(task.brief.split()) <= 125
    kinds = [name.split("_")[1] for name in task.checks]
    assert set(kinds) == {"asked", "needed"} and task.asked == kinds.count("asked") >= 2 and kinds.count("needed") >= 3
    assert all(task.asked == len(task.checks) for task in FINAL + TRIAL), "the others name every requirement"


def test_the_pages_about_the_tasks_count_right():
    def span(numbers):
        return f"{min(numbers)} to {max(numbers)}"

    page = (agents.HERE / "agents.md").read_text(encoding="utf-8")
    checks = [len(task.checks) for task in FINAL]
    assert f"It names {span(checks)} requirements, and together they name {sum(checks)}." in page
    words = [len(task.brief.split()) for task in FINAL]
    assert f"a request of about {round(sum(words) / len(words), -1):.0f} words" in page
    plan = (agents.TASKS / "short" / "README.md").read_text(encoding="utf-8")
    asked, every = sum(task.asked for task in SHORT), sum(len(task.checks) for task in SHORT)
    assert f"have only {span([len(task.brief.split()) for task in SHORT])} words" in plan
    assert [int(number) for number in re.findall(r"There are (\d+) of them", plan)] == [asked, every - asked]
    assert f"the share of the {every - asked} needed requirements" in plan and f"the share of the {asked} requirements that were asked for" in plan


def test_the_two_agents_read_the_same_but_for_the_skill():
    with_skill = agents.SYSTEM + agents.LOADED.format(name=FINAL[0].skill, text=agents.skill_text(FINAL[0].skill))
    assert with_skill.startswith(agents.SYSTEM) and "brillq" not in agents.SYSTEM.lower()
    assert agents.skill_text(FINAL[0].skill).startswith("# ")
    assert list(agents.descriptions()) == sorted({task.skill for task in FINAL})


def parts(text, complete=True, alone=None):
    return agents.parts_of(text, complete, alone)


def test_files_and_commands_in_a_reply():
    reply = f"I write two files.\n\nFILE: a.py\n{FENCE}python\nprint(1)\n{FENCE}\n\n**FILE: `data/b.md`**\n````\n{FENCE}\nx\n{FENCE}\n````\nThen:\n{FENCE}bash\n$ python a.py\nls\n{FENCE}\n"
    files, commands, cut = parts(reply)
    assert files == {"a.py": "print(1)\n", "data/b.md": f"{FENCE}\nx\n{FENCE}\n"}
    assert commands == ["python a.py\nls"] and cut == []


def test_a_reply_that_was_cut_off():
    reply = f"FILE: a.py\n{FENCE}python\nprint(1)"
    assert parts(reply, complete=False) == ({}, [], ["a.py"])
    assert parts(reply, complete=True)[0] == {"a.py": "print(1)\n"}  # only the closing fence was forgotten


def test_code_without_a_name_is_the_only_file_to_be_written():
    reply = f"{FENCE}python\nx = 1\n{FENCE}\nand\n{FENCE}python\nx = 1\ny = 2\n{FENCE}"
    assert parts(reply)[0] == {}
    assert parts(reply, alone="a.py")[0] == {"a.py": "x = 1\ny = 2\n"}


def test_long_output_is_shortened_in_the_middle():
    text = agents.shortened("a" * 5000 + "end")
    assert len(text) < 2700 and text.endswith("end") and "2,403 characters left out" in text
    assert agents.shortened("short") == "short"


def test_which_files_count():
    task = next(task for task in FINAL if task.name == "tracing/across-processes")
    made = {"tracing.py": "1", "shop.py": "2", "helper.py": "3", "example.py": "4", "notes.md": "5"}
    assert task.handed_in(made) == {"tracing.py": "1", "shop.py": "2", "helper.py": "3"}
    made |= {"tracing.py": "from ids import new\nimport json\n", "ids.py": "import hexa.small\n", "hexa/small.py": "import tracing\n", "test_tracing.py": "import tracing\n"}
    assert set(task.delivered(task.handed_in(made))) == {"tracing.py", "shop.py", "ids.py", "hexa/small.py"}, "tests are not part of it"


@pytest.mark.skipif(sys.platform == "win32", reason="the experiment runs on Linux")
def test_checks_tell_right_from_wrong(tmp_path):
    task = next(task for task in TRIAL if task.name == "trial/tools")
    assert set(agents.grade(task, task.solution).values()) == {""}
    wrong = agents.grade(task, {"results.py": "def show(rows, most=1500):\n    return 'No rows.'\n"})
    assert wrong["check_no_rows"] == "" and all(text for name, text in wrong.items() if name != "check_no_rows")


class Scripted:
    """Stands in for a model and gives these replies, one after the other."""

    model = "scripted"

    def __init__(self, *replies, written=50):
        self.replies, self.asked, self.written = list(replies), [], written

    def ask(self, messages, limit, slot=-1, seed=0, temperature=0.0):
        self.asked.append(list(messages))
        read = 100 + self.written * (len(self.asked) - 1)
        return {"text": self.replies.pop(0), "complete": True, "read": read, "read_again": 0, "written": self.written, "seconds": 1.0}


@pytest.fixture
def no_jail(monkeypatch):
    if sys.platform == "win32":
        pytest.skip("the experiment runs on Linux")
    run = agents.run
    monkeypatch.setattr(agents, "run", lambda command, folder, seconds, guest: run(command, folder, seconds, False))


WRITTEN = f"FILE: results.py\n{FENCE}python\n%s{FENCE}\n"


def test_an_agent_sees_what_comes_out_and_corrects_it(no_jail):
    task = next(task for task in TRIAL if task.name == "trial/tools")
    model = Scripted("I begin.\n" + WRITTEN % "def show(rows, most=1500):\n    return 1 / 0\n" + "\nDONE", WRITTEN % task.solution["results.py"], "DONE")
    done = agents.work(task, True, 1, model, 0)
    assert (done["finished"], done["replies"], done["written"], done["failed"]) == (True, 3, 150, {})
    assert done["files"] == task.solution
    assert "ZeroDivisionError" in model.asked[1][-1]["content"] and "5 replies are left" in model.asked[1][-1]["content"]
    assert "The example works." in model.asked[2][-1]["content"]
    assert task.skill in model.asked[0][0]["content"]
    assert done["messages"][-1] == {"role": "assistant", "content": "DONE"}


def test_the_example_of_the_task_stays_as_it_is(no_jail):
    task = next(task for task in TRIAL if task.name == "trial/tools")
    own = (WRITTEN % "print('All is well.')\n").replace("results.py", "example.py")
    model = Scripted(own + WRITTEN % "def show(rows, most=1500):\n    return 1 / 0\n" + "\nDONE", *["DONE"] * 5)
    done = agents.work(task, True, 1, model, 0)
    assert "example.py belongs to the task and stays as it is" in model.asked[1][-1]["content"]
    assert "ZeroDivisionError" in model.asked[1][-1]["content"] and "All is well." not in model.asked[1][-1]["content"]
    assert set(done["files"]) == {"results.py"} and len(done["failed"]) == 5


def test_an_agent_without_the_skill_that_never_finishes(no_jail):
    task = next(task for task in TRIAL if task.name == "trial/tools")
    model = Scripted(*["Let me think."] * 6)
    done = agents.work(task, False, 1, model, 0)
    assert (done["finished"], done["replies"], len(done["failed"])) == (False, 6, 5)
    assert "skill" not in model.asked[0][0]["content"]
    assert "There is no file and no command in your reply" in model.asked[1][-1]["content"]
    assert agents.work(task, False, 1, Scripted(*["Let me think."] * 6, written=6000), 0)["replies"] == 2  # its memory is full


def test_an_agent_that_only_says_that_it_has_worked(no_jail):
    task = next(task for task in TRIAL if task.name == "trial/tools")
    model = Scripted("Let me write results.py:\n\nAll tests pass.\n\nDONE", WRITTEN % task.solution["results.py"] + "\nDONE")
    done = agents.work(task, True, 1, model, 0)
    assert model.asked[1][-1]["content"].startswith("The folder holds no file of yours, so the work is not finished. There is no file")
    assert (done["finished"], done["replies"], done["failed"]) == (True, 2, {})


@pytest.mark.skipif(sys.platform == "win32", reason="symlinks need privileges on Windows")
def test_a_file_takes_the_place_of_whatever_a_command_has_left_there(tmp_path):
    (tmp_path / "outside.txt").write_text("mine", encoding="utf-8")
    folder = tmp_path / "agent"
    (folder / "b.py").mkdir(parents=True)
    (folder / "a.py").symlink_to(tmp_path / "outside.txt")
    (folder / "lib").symlink_to(tmp_path)
    for name in ("a.py", "b.py", "lib/c.py"):
        agents.write(folder, name, "x = 1\n")
        assert (folder / name).read_text(encoding="utf-8") == "x = 1\n" and not (folder / name).is_symlink()
    assert sorted(path.name for path in tmp_path.iterdir()) == ["agent", "outside.txt"]
    assert (tmp_path / "outside.txt").read_text(encoding="utf-8") == "mine"


def test_the_tasks_can_be_done_in_groups(tmp_path, no_jail, monkeypatch):
    @contextlib.contextmanager
    def answering(*_):
        yield types.SimpleNamespace(slots=2)

    monkeypatch.setattr(agents, "run", lambda *_, **__: (0, "ready"))
    monkeypatch.setattr(agents, "answering", answering)
    monkeypatch.setattr(agents, "choose", lambda name, *_: {"model": "m", "task": name, "chosen": "NONE"})
    monkeypatch.setattr(agents, "work", lambda task, skill, number, *_: {
        "model": "m", "task": task.name, "skill": skill, "run": number, "checks": 5, "failed": {}, "replies": 1, "written": 9})

    def asked(kind="", **options):
        agents.ask("m", "1/1", tmp_path, kind, 2, tmp_path, **options)
        rows = [json.loads(line) for line in (tmp_path / "m-1-of-1.jsonl").read_text(encoding="utf-8").splitlines()]
        return {row["task"] for row in rows if "chosen" in row}, sorted((row["task"], row["run"], row["skill"]) for row in rows if "checks" in row)

    names = {task.name for task in FINAL}
    first, second = asked(only="budgets/,edits/", choices=False), asked(only="tools/")
    assert first[0] == set() and {name.split("/")[0] for name, _, _ in first[1]} == {"budgets", "edits"} and len(first[1]) == 6 * 2 * 2
    assert second[0] == names | set(agents.OTHER) and len(second[1]) == 3 * 2 * 2
    assert {name for name, _, _ in asked()[1]} == names
    chosen, done = asked(agents.SHORT, choices=False)
    assert not chosen and {name for name, _, _ in done} == {task.name for task in SHORT} and len(done) == 20 * 2 * 2


def test_a_file_that_cannot_be_written_is_reported(tmp_path, no_jail, monkeypatch):
    def refuse(*_):
        raise PermissionError(1, "Operation not permitted")

    monkeypatch.setattr(agents, "write", refuse)
    seen, well = agents.act(TRIAL[0], tmp_path, {"a.py": "x = 1\n"}, [], [], 1)
    assert "a.py could not be written: Operation not permitted." in seen and not well


def test_questions_wait_until_the_memory_has_room_for_them():
    server = open_models.Server("gemma-4-e4b", 1, 4, 1000)
    held, seen = threading.Event(), []

    def ask(tokens):
        with server._room(tokens):
            seen.append(tokens)
            held.wait(5)

    first = [threading.Thread(target=ask, args=(tokens,)) for tokens in (500, 400)]
    for thread in first:
        thread.start()
    while len(seen) < 2:
        time.sleep(0.001)
    waiting = threading.Thread(target=ask, args=(5000,))  # more than there is: it waits until nobody else asks
    waiting.start()
    waiting.join(0.05)
    assert sorted(seen) == [400, 500]
    held.set()
    for thread in (*first, waiting):
        thread.join(5)
    assert seen[-1] == 5000


CALL = "<|channel|>analysis<|message|>Look first.<|end|><|start|>assistant<|channel|>{}<|message|>{}<|call|>"


@pytest.mark.parametrize(("raw", "commands"), [
    (CALL.format("commentary to=container.exec code", json.dumps({"cmd": ["bash", "-lc", "ls -la\npython example.py"]})), ["ls -la\npython example.py"]),
    (CALL.format("commentary to=container.exec json", json.dumps({"cmd": ["python", "-c", "print('a b')"]})), ["python -c 'print('\"'\"'a b'\"'\"')'"]),
    ("<|channel|>analysis to=python code<|message|>print(1)", ["python - <<'END_OF_PROGRAM'\nprint(1)\nEND_OF_PROGRAM"]),
    ("<|start|>assistant to=functions.shell<|channel|>commentary json<|message|>{\"command\": \"echo '```'\"}<|call|>", ["echo '```'"]),
])
def test_a_call_of_the_shell_that_gpt_oss_knows_counts_as_a_command(raw, commands):
    assert agents.parts_of(open_models.said(raw), True, None) == ({}, commands, [])


def test_what_gpt_oss_says_is_told_apart_from_what_it_thinks():
    final = "FILE: a.py\n```python\nx = 1\n```\n\nDONE"
    assert open_models.said(f"<|channel|>analysis<|message|>Easy.<|end|><|start|>assistant<|channel|>final<|message|>{final}<|return|>") == final
    assert open_models.said(f"<|channel|>final<|message|>{final}") == final
    assert open_models.said("<|channel|>analysis<|message|>Cut off while thin") == ""
    other = open_models.said(CALL.format("commentary to=repo_browser.open_file json", '{"path": "a.py"}'))
    assert other == '(a call of the tool repo_browser.open_file: {"path": "a.py"})' and agents.parts_of(other, True, None) == ({}, [], [])


def test_a_model_at_an_address_can_do_the_tasks_too(monkeypatch):
    asked = []

    class Provider(BaseHTTPRequestHandler):
        def do_POST(self):
            asked.append((self.path, self.headers["Authorization"], json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            answer = json.dumps({"choices": [{"message": {"content": None}, "finish_reason": "length"}],
                                 "usage": {"prompt_tokens": 120, "completion_tokens": 30, "prompt_tokens_details": {"cached_tokens": 100}}}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(answer)))
            self.end_headers()
            self.wfile.write(answer)

        def log_message(self, *args):
            pass

    monkeypatch.setenv("API_KEY", "secret")
    with HTTPServer(("127.0.0.1", 0), Provider) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with agents.answering("model-x", Path(), f"http://127.0.0.1:{server.server_port}/v1/") as model:
                reply = model.ask([{"role": "user", "content": "Hello"}], 50)
        finally:
            server.shutdown()
    assert asked == [("/v1/chat/completions", "Bearer secret", {"model": "model-x", "messages": [{"role": "user", "content": "Hello"}], "max_completion_tokens": 50})]
    assert {key: reply[key] for key in reply if key != "seconds"} == {"text": "", "complete": False, "read": 120, "read_again": 100, "written": 30}


def run_of(model, task, number, skill, failed, **values):
    return {"model": model, "task": task, "run": number, "skill": skill, "failed": failed, "failed besides": 0, "checks": 10, "asked": 10, "finished": True, "replies": 2, "read": 3000.0,
            "read_again": 1000.0, "written": 1000.0, "seconds": 100.0, "waited": 1.0, "lines": 50, "findings": 2, "complexity": 3.0, "broken": 0, "packages": [], "missed": [], **values}


def test_a_part_that_was_done_again_counts_once(tmp_path):
    pytest.importorskip("radon")
    task = FINAL[0]
    code = {name: "def ready():\n    return True\n" for name in task.solution if name.endswith(".py")}

    def part(name, *rows):
        path = tmp_path / name / "model.jsonl"
        path.parent.mkdir(parents=True)
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def done(number, skill, failed):
        own = {name: "from brillq_fuse import Fuse\nimport brillq_ledger\n" + text for name, text in code.items()} if skill else code
        return {**run_of("m", task.name, number, skill, failed), "files": own}

    part("runs-0-1", {"model": "m", "task": task.name, "chosen": "NONE"}, done(1, True, ["check_one"]), done(1, False, ["check_one", "check_two"]))
    judged_again = {**done(2, False, ["check_one", "check_needed_two"]), "failed at first": ["check_one", "check_three", "check_four"]}
    part("runs-0-2", {"model": "m", "task": task.name, "chosen": task.skill}, done(1, True, []), done(1, False, ["check_one"]), done(2, True, []), judged_again)
    agents.collect([tmp_path], tmp_path)
    runs = effect.runs(tmp_path)
    assert [(run["run"], run["skill"], run["failed"]) for run in runs] == [(1, True, 0), (1, False, 1), (2, True, 0), (2, False, 2)], "the last time holds"
    assert [run["packages"] for run in runs] == [["brillq_fuse", "brillq_ledger"], []] * 2
    assert [run.get("at first") for run in runs] == [None, None, None, {"failed": 3, "failed besides": 0}]
    assert {key: runs[3][key] for key in ("missed", "failed besides", "now met", "now missed")} == {"missed": ["check_needed_two", "check_one"], "failed besides": 1, "now met": 2, "now missed": 1}
    assert effect.chosen(tmp_path)["tasks for a skill"] == {"asked": 1, "right": 1}


def test_stored_runs_can_be_judged_again(tmp_path, no_jail, capsys):
    task = next(task for task in TRIAL if task.name == "trial/tools")
    wrong = {"results.py": "def show(rows, most=1500):\n    return 'No rows.'\n"}
    missed = {name: "AssertionError" for name in task.checks if name != "check_no_rows"}
    line = "a\u2028b"  # a line break for Python, but not one between two runs
    rows = [
        {"model": "m", "task": task.name, "chosen": "NONE"},
        {"model": "m", "task": task.name, "run": 1, "checks": 5, "files": task.solution, "failed": {"check_no_rows": line}},  # a check refused it that has been corrected
        {"model": "m", "task": task.name, "run": 2, "checks": 5, "files": wrong, "failed": missed},
        {"model": "m", "task": task.name, "run": 3, "checks": 5, "files": wrong, "failed": {}},
        {"model": "m", "task": "trial/edits", "run": 1, "checks": 5, "files": {}, "failed": {}},
    ]
    path = tmp_path / "77" / "m-1-of-1.jsonl"
    path.parent.mkdir()
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    for _ in range(2):  # the second time finds nothing to change, and the first verdict is still there
        agents.judge([tmp_path], "trial/tools")
        again = agents.stored([tmp_path])[path]
        assert [row for row in again if row.get("run") not in (1, 3)] == [rows[0], rows[2]] and again[4] == rows[4]
        assert again[1] == {**rows[1], "failed": {}, "failed at first": {"check_no_rows": line}}
        assert again[3]["failed"].keys() == missed.keys() and again[3]["failed at first"] == {}
    first, second = capsys.readouterr().out.splitlines()
    assert first == "runs judged again: 3, with other verdicts: 2 (from missed to met: 1, from met to missed: 4)"
    assert second == "runs judged again: 3, with other verdicts: 0 (from missed to met: 0, from met to missed: 0)"


def test_a_model_that_did_not_get_through_is_given_apart(tmp_path, monkeypatch):
    found = [run_of(model, f"x/{i}", number, with_skill, failed=0 if with_skill else 1)
             for model in ("quick", "slow") for i in range(2) for number in (1, 2) for with_skill in (True, False)]
    del found[-4:-1]  # the slow model has still to do a task with the skill, and another one both ways
    monkeypatch.setattr(effect, "runs", lambda folder: found)
    (tmp_path / "choices.csv").write_text("model,task,chosen\nquick,x/0,brillq-agent-x\n", encoding="utf-8")
    everything = effect.figures(tmp_path)
    result = everything["tasks that name every requirement"]
    assert list(everything) == ["tasks that name every requirement", "the right skill chosen"]
    assert result["models"] == ["quick"] and result["runs"] == 8 and set(result["by model"]) == {"quick"}
    slow = result["models that did not get through"]["slow"]
    assert (slow["runs"], slow["planned"], slow["pairs of runs"], slow["tasks"]) == (5, 8, 2, 1)
    assert slow["requirements met"]["with"]["value"] == 1 > slow["requirements met"]["without"]["value"]
    last = effect.tables(everything)[-2]
    assert last[1][:4] == ["slow", "5 of 8", 2, "100.0%"]
    found[:] = [run for run in found if run["model"] == "slow"] + [run_of("slow", "x/2", 1, True, 0)]
    with pytest.raises(ValueError, match="no model that did every task"):
        effect.figures(tmp_path)
    assert effect.unfinished(found[-1:], 8) == {"runs": 1, "planned": 8, "pairs of runs": 0, "tasks": 0}


def test_short_requests_have_figures_of_their_own(tmp_path, monkeypatch):
    values = {"asked": 4}  # of ten checks
    short = [run_of(model, f"short/{skill}/{i}", number, with_skill, failed=3 if with_skill else 6, **{"failed besides": 2 if with_skill else 5}, **values)
             for model in ("a", "b") for skill in ("x", "y") for i in range(2) for number in (1, 2, 3) for with_skill in (True, False)]
    full = [run_of(model, f"x/{i}", number, with_skill, failed=1) for model in ("a", "b", "c") for i in range(3) for number in (1, 2, 3) for with_skill in (True, False)]
    (tmp_path / "choices.csv").write_text("model,task,chosen\na,x/0,brillq-agent-x\n", encoding="utf-8")
    monkeypatch.setattr(effect, "runs", lambda folder: full + short)
    both = effect.figures(tmp_path)
    assert both["tasks that name every requirement"]["all models"]["requirements met"]["difference"]["value"] == 0
    result = both["requests that do not say everything"]
    assert (result["tasks"], result["models"], result["runs"], result["requirements"], result["requirements that the requests do not name"]) == (4, ["a", "b"], 48, 40, 24)
    main, named = ([result["all models"][measure][key]["value"] for key in ("with", "without", "difference")] for measure in (effect.BESIDES, effect.NAMED))
    assert main == [0.6667, 0.1667, 0.5] and named == [0.75, 0.75, 0.0]
    assert result["pairs of a model and a task"] == {"better": 8, "worse": 0, "the same": 0} and list(result["by skill"]) == ["x", "y"]
    made = effect.tables(both)
    assert [rows[0][0] for rows in made] == [
        "3 tasks, 3 models, 3 runs of each", "3 tasks, by model: requirements met", "3 tasks, by skill: requirements met", "3 tasks, one by one: requirements met",
        "3 tasks, how the runs ended", "the right one of ten skills chosen", "4 short requests, 2 models, 3 runs of each",
        *(f"4 short requests, {what}: {effect.BESIDES}" for what in ("by model", "by skill", "one by one")), "4 short requests, how the runs ended"]
    assert made[4][1:] == [["the agent said that it was done", 27, 27, "90.0%", "90.0%"], ["its replies were used up", 0, 0, "-", "-"],
                            ["its conversation was full before that", 0, 0, "-", "-"], ["no requirement met at all, in either case", 0, 0, "-", "-"],
                            ["its files import a package of brillQ, in either case", 0, 0, "-", "-"]]
    assert made[7][1] == ["a", "66.7%", "16.7%", "+50.0", "+50.0 to +50.0", "75.0%", "75.0%", "0.0%", "0.0%", "+0.0%"]
    old = "\n\n".join(f"| {re.sub('[0-9]+', '99', rows[0][0])} | old |\n|---|---:|\n| old | 1 |" for rows in made)
    page = effect.page(f"Words | before\n\n{old}\n\nWords after", both)
    assert "old" not in page and page.startswith("Words | before\n\n| 3 tasks, 3 models, 3 runs of each | with the skill |") and page.endswith(" |\n\nWords after")
    assert effect.page(page, both) == page and page.count("\n|---|---:|") == len(made)
    with pytest.raises(ValueError, match="0 tables that begin with: 3 tasks, 3 models"):
        effect.page("no table", both)
    monkeypatch.setattr(effect, "runs", lambda folder: short)
    (tmp_path / "choices.csv").unlink()
    assert effect.figures(tmp_path) == {"requests that do not say everything": result}
    monkeypatch.setattr(effect, "runs", lambda folder: [])
    with pytest.raises(ValueError, match="holds no runs"):
        effect.figures(tmp_path)


def test_a_run_that_was_stopped_is_told_by_what_stopped_it():
    found = [run_of("a", "x/1", 1, True, 0, replies=agents.REPLIES), run_of("a", "x/1", 2, True, 6, finished=False, replies=agents.REPLIES),
             run_of("a", "x/1", 3, True, 8, finished=False, replies=agents.REPLIES - 2)]
    ends = effect.endings(found, "requirements met")
    assert [(end, own["with"]) for end, own in list(ends.items())[:3]] == [
        ("the agent said that it was done", {"runs": 1, "requirements met": 1.0}), ("its replies were used up", {"runs": 1, "requirements met": 0.4}),
        ("its conversation was full before that", {"runs": 1, "requirements met": 0.2})]


def test_the_pages_say_how_far_the_skills_differ_from_those_that_the_agents_read():
    """Counted with git. A copy without the history of the repository cannot tell."""
    readme, page = ((ROOT / name).read_text(encoding="utf-8") for name in ("README.md", "validation/agents.md"))
    [commit] = set(re.findall(r"in commit \[`(\w+)`\]", readme + page))
    try:
        found = subprocess.run(["git", "-C", str(ROOT), "diff", "--numstat", commit, "--", "skills/*/SKILL.md"], capture_output=True, text=True, encoding="utf-8")
    except OSError:
        pytest.skip("git is not installed")
    if found.returncode:
        pytest.skip("the commit that the agents read is not in this copy")
    number = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]
    lines = {line.split("/")[1]: int(line.split("\t")[0]) for line in found.stdout.splitlines()}
    assert f"In the package {number[len(lines)]} skills differ from it, in {number[sum(lines.values())]} lines." in page
    assert all(f"`{skill}` in {number[count]}: " in page for skill, count in lines.items())
    assert f"In the package {number[len(lines)]} of them" in readme and f"differ from that in [{number[sum(lines.values())]} lines]" in readme


def test_what_the_checks_said_before_they_were_corrected():
    found = [run_of("a", f"short/x/{i}", number, with_skill, failed=2, **{"failed besides": 2}, asked=5) for i in range(2) for number in (1, 2, 3) for with_skill in (True, False)]
    measures = [effect.BESIDES, effect.NAMED, "tasks solved in full", "cost of a task"]
    assert "before checks were corrected" not in effect.experiment(found, measures)
    for run in found[:3]:
        run.update({"at first": {"failed": 4, "failed besides": 3}, "now met": 2, "now missed": 0})
    result = effect.experiment(found, measures)
    earlier = result["before checks were corrected"]
    assert earlier["verdicts changed"] == {"now met": {"with": 4, "without": 2}, "now missed": {"with": 0, "without": 0}} and list(earlier)[1:] == measures[:3]
    assert [result["all models"][effect.BESIDES][arm]["value"] for arm in ("with", "without")] == [0.6, 0.6]
    assert [earlier[effect.BESIDES][arm]["value"] for arm in ("with", "without")] == [0.5333, 0.5667]
    [rows] = [rows for rows in effect.of_experiment(result, "short requests") if "before" in rows[0][0]]
    assert rows[0][0] == "2 short requests, before checks were corrected" and rows[1][:3] == [effect.BESIDES, "53.3%", "56.7%"]


def test_requirements_that_the_groups_meet_most_differently():
    task, often, seldom, asked = "short/tools/search", "check_needed_a_closed_catalogue", "check_needed_nothing_found", "check_asked_the_products"
    missed = {(1, True): [asked], (2, True): [asked, seldom], (3, True): [], (1, False): [often], (2, False): [often], (3, False): []}
    found = [{**run_of("a", task, number, skill, 0, asked=5), "missed": own} for (number, skill), own in missed.items()]
    assert [(row["named"], row["with"], row["without"], row["runs"]) for row in effect.apart(found[:2] + found[3:5])] == [(False, 2, 0, 2), (False, 1, 2, 2), (True, 0, 2, 2)]
    assert effect.apart(found) == [
        {"task": task, "requirement": effect.sentence(task, often), "named": False, "with": 3, "without": 1, "runs": 3},
        {"task": task, "requirement": effect.sentence(task, asked), "named": True, "with": 1, "without": 3, "runs": 3}]
    assert effect.sentence(task, often).endswith(".") and '"' not in effect.sentence(task, often)
    result = effect.experiment(found, [effect.BESIDES, effect.NAMED, "tasks solved in full", "cost of a task"])
    assert effect.of_experiment(result, "short requests")[-1] == [
        ["1 short requests, what the groups meet most differently", "named in the request", "with the skill", "without it"],
        [f"tools/search: {effect.sentence(task, often)}", "no", "3 of 3", "1 of 3"], [f"tools/search: {effect.sentence(task, asked)}", "yes", "1 of 3", "3 of 3"]]


def test_the_page_shows_the_stored_figures():
    stored = json.loads((ROOT / "validation" / "results.json").read_text(encoding="utf-8"))[effect.NAME]
    page = effect.PAGE.read_text(encoding="utf-8")
    assert effect.page(page, stored) == page, "python validation/effect.py --page writes the tables anew"
    shown = "\n".join(effect.markdown(rows) for rows in effect.tables(stored))
    section = re.search(r"(?s)## 🧪 Do agents work better with the skills\?\n.*?(?=\n## )", (ROOT / "README.md").read_text(encoding="utf-8"))[0]
    told = re.sub(r"(?m)^\|.*", "", page) + re.sub(r"<[^>]+>", "", section)  # what the picture says stands in tests/test_project.py
    runs = effect.runs(ROOT / "validation")
    long, short = (effect.finished([run for run in runs if run["task"].startswith(effect.SHORT) == kind])[0] for kind in (False, True))
    together = []  # the requirements counted over all runs, which is not the mean over the runs
    for own, asked in ((long, 0), (short, 1)):
        for arm in ([run for run in own if run["skill"] == skill] for skill in (True, False)):
            of = sum(run["checks"] - asked * run["asked"] for run in arm)
            together.append((of - sum(run["failed besides" if asked else "failed"] for run in arm), of))
    (one, of), (two, _), (three, left), (four, _) = together
    assert f"{one:,.0f} of {of:,.0f} requirements of the long tasks were met with the skill and {two:,.0f} without it ({one / of:.1%} and {two / of:.1%})" in page
    assert f"{three:,.0f} and {four:,.0f} of {left:,.0f} ({three / left:.1%} and {four / left:.1%})" in page
    shares = re.compile(r"\d+(?:\.\d+)?%")
    assert set(shares.findall(told)) - {"95%", *(f"{met / all_:.1%}" for met, all_ in together)} <= set(shares.findall(shown)), "every share in the words stands in a table"
    ended = [[sum(end(run) for run in own) for own in (long, short)] for end in [*effect.ENDS.values()][1:3]]
    assert f"{ended[0][0]} and {ended[0][1]} times because its six replies were used up, {ended[1][0]} times and twice because" in page and ended[1][1] == 2
    assert f"In {sum(map(sum, ended))} of {len(long + short)} runs the agent was stopped" in section
    assert f"{sum(ended[0])} had used up their six replies, {sum(ended[1])} the {agents.MEMORY:,} tokens" in section and agents.REPLIES == 6
    changed = stored["requests that do not say everything"]["before checks were corrected"]["verdicts changed"]
    met, missed = ([*own.values()] for own in changed.values())
    assert f"{sum(met)} verdicts went from missed to met, {met[0]} with the skill and {met[1]} without it, and {sum(missed)} the other way" in page
    assert f"in {sum(not run['finished'] for run in short)} of the {len(short)} on short requests" in page


def test_what_the_skills_change():
    found = [run_of(model, f"{skill}/{i}", number, with_skill, failed=(1 if with_skill else 3) if i else 0, written=2000.0 if with_skill else 1000.0)
             for model in ("a", "b") for skill in ("x", "y") for i in range(3) for number in (1, 2, 3) for with_skill in (True, False)]
    met = effect.compare(found, "requirements met")
    assert [met[key]["value"] for key in ("with", "without", "difference")] == [0.9333, 0.8, 0.1333]
    low, high = met["difference"]["interval"]
    assert 0 < low < 0.1333 < high <= 0.2
    assert met["with"]["interval"][0] < 0.9333 < met["with"]["interval"][1] and met["without"]["interval"][1] > 0.8
    assert effect.compare(found, "requirements missed in a task")["difference"]["value"] == -1.3333
    assert effect.compare(found, "tasks solved in all three runs")["with"]["value"] == 0.3333
    assert effect.cost(found[1]) == 2000 + 100 + 5000
    assert effect.compare(found, "cost of a task")["difference"]["value"] == round(12100 / 7100 - 1, 4)
    assert effect.compare(found, "cost of a solved task")["with"]["value"] == 3 * 12100
    assert effect.better_and_worse(found) == {"better": 8, "worse": 0, "the same": 4}
    assert effect.compare(found, "requirements met") == met, "the same draws every time"
    unsolved = [{**run, "failed": 1} for run in found]
    assert effect.compare(unsolved, "cost of a solved task")["difference"] is None
    assert effect.text("requirements met", met)[:3] == ["93.3%", "80.0%", "+13.3"]
    assert effect.text("cost of a task", effect.compare(found, "cost of a task"))[:3] == ["12,100", "7,100", "+70.4%"]
    assert effect.text("requirements missed in a task", effect.compare(found, "requirements missed in a task"))[:3] == ["0.67", "2.00", "-1.33"]
