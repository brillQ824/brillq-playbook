"""The bundled skills, and installing them where agents look for skills.

Nothing is deleted: a skill folder that was changed locally, or that this
package did not install, is left alone unless ``force`` is given, and then it
is moved to a ``.skill-backups`` folder next to the skills folder. A skill is
copied completely before it takes its place, so an interrupted install leaves
the folder as it was. The only folders that are removed are working folders of
an install, which are known by a note that the install put into them.
"""

from __future__ import annotations

import contextlib
import errno
import hashlib
import json
import os
import re
import shutil
import tempfile
import time
from collections.abc import Iterator
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Any

from ._console import one_line
from .frontmatter import parse

PACKAGE = "brillq-playbook"
NOTE = f".{PACKAGE}-working-folder"  # a file in every working folder of an install, by which one that was left behind is known
TARGETS = {"agents": Path(".agents") / "skills", "claude": Path(".claude") / "skills"}
IGNORED = {"__pycache__", ".DS_Store"}


@dataclass(frozen=True)
class Skill:
    """A skill shipped with this package."""

    name: str
    description: str
    path: Path

    @property
    def summary(self) -> str:
        first = self.description.split(". ")[0].strip()
        return first if first.endswith(".") else first + "."


def bundled_root() -> Path:
    """The folder holding the bundled skills (installed wheel or source checkout)."""
    packaged = Path(str(files(__package__))) / "skills"
    if (packaged / "brillq-agent-architecture").is_dir():
        return packaged
    return Path(__file__).resolve().parents[2] / "skills"


def bundled() -> list[Skill]:
    """All bundled skills in alphabetical order."""
    skills = []
    root = bundled_root()
    for folder in sorted(p for p in root.iterdir() if (p / "SKILL.md").is_file()):
        data = parse((folder / "SKILL.md").read_text(encoding="utf-8")).data
        skills.append(Skill(str(data.get("name", folder.name)), str(data.get("description", "")).strip(), folder))
    return skills


def get(name: str) -> Skill:
    for skill in bundled():
        if skill.name == name:
            return skill
    names = ", ".join(s.name for s in bundled())
    raise KeyError(f"no bundled skill called '{name}'; the skills are: {names}")


def target_dir(client: str = "agents", user: bool = False, path: str | Path | None = None,
               cwd: Path | None = None) -> Path:
    """Where skills go: ``.agents/skills`` (read by many clients) or ``.claude/skills``, in the project or home folder."""
    if path:
        return Path(path).expanduser()
    if client not in TARGETS:
        raise ValueError(f"unknown client '{client}'; use one of {', '.join(TARGETS)} or give a path")
    base = Path.home() if user else Path(cwd or Path.cwd())
    return base / TARGETS[client]


def tree_hashes(folder: Path) -> dict[str, str]:
    """SHA-256 of every file in a folder, by relative path. Line endings of text do not count, because
    version control changes them on checkout; a symbolic link is recorded by its target."""
    out = {}
    for path in sorted(folder.rglob("*")):
        relative = path.relative_to(folder)
        if IGNORED & set(relative.parts) or path.suffix in (".pyc", ".pyo"):
            continue
        if path.is_symlink():
            out[relative.as_posix()] = f"link:{os.readlink(path)}"
        elif path.is_file():
            data = path.read_bytes()
            if b"\0" not in data:
                data = data.replace(b"\r\n", b"\n")
            out[relative.as_posix()] = hashlib.sha256(data).hexdigest()
    return out


@dataclass
class Result:
    """What happened to one skill."""

    skill: str
    status: str
    detail: str = ""
    backup: Path | None = None

    def __str__(self) -> str:
        return f"{self.skill:<34} {self.status}" + (f": {one_line(self.detail)}" if self.detail else "")


def _manifest_path(target: Path) -> Path:
    return target / f".{PACKAGE}.json"


def _read_records(target: Path) -> dict[str, dict[str, Any]]:
    """What was installed, by skill. A damaged record counts as none, which protects the folders."""
    try:
        data = json.loads(_manifest_path(target).read_text(encoding="utf-8"))
        return {str(k): v for k, v in data["skills"].items() if isinstance(v, dict) and isinstance(v.get("files"), dict)}
    except (FileNotFoundError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def _write_records(target: Path, version: str, records: dict[str, dict[str, Any]]) -> None:
    path = _manifest_path(target)
    draft = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    text = json.dumps({"package": PACKAGE, "version": version, "skills": records}, indent=2, sort_keys=True)
    try:
        draft.write_text(text + "\n", encoding="utf-8")
        os.replace(draft, path)
    finally:
        draft.unlink(missing_ok=True)


def _order(version: object) -> list[int]:
    return [int(n) for n in re.findall(r"\d+", str(version).split("+")[0])]


def _changed(current: dict[str, str], recorded: dict[str, str]) -> list[str]:
    keys = set(current) | set(recorded)
    return sorted(k for k in keys if current.get(k) != recorded.get(k))


def _copy(source: Path, dest: Path) -> None:
    shutil.copytree(source, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".DS_Store"))


@contextlib.contextmanager
def _staging(target: Path) -> Iterator[Path]:
    """A hidden working folder on the same disk as the skills, removed afterwards. One that a killed install left
    behind goes a day later. It is known by the note in it: a folder of the user's with such a name stays."""
    for left in target.glob(f".{PACKAGE}-*"):
        if (left / NOTE).is_file() and time.time() - left.stat().st_mtime > 86400:
            shutil.rmtree(left, ignore_errors=True)
    folder = Path(tempfile.mkdtemp(prefix=f".{PACKAGE}-", dir=target))
    try:
        (folder / NOTE).write_text(f"A working folder of {PACKAGE} install. The next install removes it when it is a day old.\n", encoding="utf-8")
        yield folder
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _move(source: Path, dest: Path) -> None:
    if source.is_symlink():  # a relative link would point elsewhere from its new place
        os.symlink(source.resolve(), dest, target_is_directory=source.is_dir())
        source.unlink()
    else:
        try:
            os.rename(source, dest)
        except OSError as error:
            if error.errno != errno.EXDEV:
                raise  # a folder that cannot be moved stays, and no copy of it is left at the other place
            shutil.move(str(source), str(dest))  # to another disk


def _put(skill: Skill, target: Path, backup: Path | None = None) -> None:
    """Put a complete copy of the skill in its place. The folder that is there goes to ``backup``,
    or away when there is none; it comes back when the copy cannot take its place."""
    target.mkdir(parents=True, exist_ok=True)
    dest = target / skill.name
    with _staging(target) as stage:
        _copy(skill.path, stage / "new")
        old = None
        if os.path.lexists(dest):
            old = backup or stage / "old"
            old.parent.mkdir(parents=True, exist_ok=True)
            _move(dest, old)
        try:
            os.rename(stage / "new", dest)
        except BaseException:
            if old is not None and not os.path.lexists(dest):
                _move(old, dest)
            raise


def _backup_path(target: Path, name: str) -> Path:
    base = target.parent / ".skill-backups" / f"{name}-{time.strftime('%Y%m%d-%H%M%S')}"
    path, number = base, 2
    while os.path.lexists(path):
        path, number = base.with_name(f"{base.name}-{number}"), number + 1
    return path


def _reason_to_keep(dest: Path, current: dict[str, str], record: dict[str, Any] | None, version: str) -> str:
    """Why an existing folder must not be replaced without ``force``; empty when it may be updated."""
    if dest.is_symlink():
        return f"it is a link to {os.readlink(dest)}"
    if record is None:
        return "the folder exists and was not installed by this package"
    if current != record["files"]:
        return f"changed locally ({', '.join(_changed(current, record['files'])[:4])})"
    if _order(record.get("version")) > _order(version):
        return f"version {record.get('version')} is installed, newer than {version}"
    return ""


def install(skills: list[Skill], target: Path, version: str, force: bool = False, dry_run: bool = False) -> list[Result]:
    """Copy skills into the target folder and record what was installed."""
    records = _read_records(target)
    results = []
    for skill in skills:
        dest = target / skill.name
        new = tree_hashes(skill.path)
        record = records.get(skill.name)
        backup = None
        if not os.path.lexists(dest):
            result = Result(skill.name, "installed")
        else:
            current = tree_hashes(dest)
            reason = _reason_to_keep(dest, current, record, version)
            if current == new:
                result = Result(skill.name, "up to date")
            elif not reason:
                result = Result(skill.name, "updated", f"from {(record or {}).get('version', 'an earlier version')}")
            elif force:
                backup = _backup_path(target, skill.name)
                result = Result(skill.name, "replaced", f"{reason}; the old folder is in {backup}", backup)
            else:
                results.append(Result(skill.name, "skipped", reason + "; use --force to replace it (the old folder is kept as a backup)"))
                continue
        results.append(result)
        if not dry_run:
            if result.status != "up to date":
                _put(skill, target, backup)
            records[skill.name] = {"version": version, "files": new}
            _write_records(target, version, records)  # after every skill, in case the next one fails
    return results


def status(skills: list[Skill], target: Path, version: str) -> list[Result]:
    """Compare installed skills with the bundled ones."""
    records = _read_records(target)
    results = []
    for skill in skills:
        dest = target / skill.name
        record = records.get(skill.name)
        if not os.path.lexists(dest):
            results.append(Result(skill.name, "not installed"))
            continue
        current = tree_hashes(dest)
        if current == tree_hashes(skill.path):
            results.append(Result(skill.name, "up to date"))
        elif not record:
            results.append(Result(skill.name, "not from this package", "a folder with this name exists"))
        elif current != record["files"]:
            results.append(Result(skill.name, "changed locally", ", ".join(_changed(current, record["files"])[:6])))
        else:
            state = "newer version" if _order(record.get("version")) > _order(version) else "older version"
            results.append(Result(skill.name, state, f"{record.get('version')} installed, {version} available"))
    return results
