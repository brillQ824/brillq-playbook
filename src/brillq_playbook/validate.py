"""Check Agent Skills against the specification and for problems that make them work badly.

Errors break the specification or a client. Warnings make a skill load too much,
trigger badly or point at files that are not there. Notes are worth a look.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from dataclasses import dataclass, field
from functools import cache, lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from . import consistency
from ._console import one_line
from .frontmatter import SPACES, parse, signs
from .tokens import estimate_tokens
from .unseen import TAGS, TURNS, said, unseen

ALLOWED = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
SKILL_DIRS = ("scripts", "references", "assets")
# The lengths are limited so that a file made to be slow (thousands of open brackets) takes no longer than any other.
LINK = re.compile(r"(?<!!)\[[^\]]{0,500}\]\(\s{0,50}(?:<([^<>]{1,500})>|([^)\s<>]{1,500}))(?:\s{1,50}(?:\"[^\"]{0,500}\"|'[^']{0,500}'))?\s{0,50}\)")
IMAGE = re.compile(r"!\[[^\]]{0,500}\]\(\s{0,50}(?:<([^<>]{1,500})>|([^)\s<>]{1,500}))")
MENTION = re.compile(r"(?<![\w./-])((?:scripts|references|assets)/[\w./-]{0,300}\w)")
CODE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
PATTERN = re.compile(r"[-./]*[<*{$\[\u2026]|:\d")  # what follows the fixed part of references/<name>.md or a line number
STAND_IN = re.compile(r"/(?:\w|(?:[a-z]+[_-]?)?name|file|script)\.\w+$|/node_modules\b|(?<![a-z])(?:foo|bar|baz|x{2,}|y{2,}|my|your)(?![a-z])", re.I)
BLANK = re.compile(r"[.\u2026/]+|.*(?:\.\.\.|[\u2026{}*$]).*")  # [Title](...) and [Title]({page}.md) show what a link looks like
# What a sentence says before a file that is not one of the skill: "the build skill's `references/x.md`", "for example
# `scripts/x.py`", "the folder must contain `scripts/x.py`", "write the notes to `references/x.md`".
OF_ANOTHER = re.compile(r"""(?:(?<!\bthe\ skill)(?<!\bthis\ skill)['\u2019]s|\b(?:its|their))[\s`*#("]*$
    | (?<!\bthe)(?<!\bthis)\ skill(?:['\u2019]s|\ itself)\b[^.;]{0,120}$
    | \b(?:examples?|for\ instance|such\ as|e\.g\.?|contains?|containing)(?![\w-]) | \u4f8b\u5982 | \u6bd4\u5982
    | (?-i:\bInclude)\ [`*("]*$ | (?:^|<!--|\bfile\ (?:is|was))\s*(?:auto-?)?generated\ (?:by|from|with)\b[^.;]{0,200}$
    | \b(?:creat|writ|generat|sav|produc|stor|delet|remov|overwrit|export|paste|append)\w*
      (?:\s+(?!\W*(?:with|using|via|by|run|see|read|per|as|from|follow\w*|accord\w*|in)\b)[^\s.;]+){0,10}[\s("'`*\[]*$""", re.I | re.X)
INTO = re.compile(r"(?:^|\s)(?:>{1,2}|-o|--out(?:put)?(?:-\w+)?|tee)[\s=\"'`]*$")  # a command that writes to the file that follows
OTHER_SKILLS = re.compile(r"\bSKILL\.md\b|\b(?:skills|(?:new|another|other|each|every)\ skill)\b")
# What stands right before and right after a file that may be missing or that the skill writes.
PROMISED = re.compile(r"""\b(?:if|when)\s+(?:it\s+)?(?:is\s+)?(?:present|available|exists)[\s,:("'`*\[]*$
    | (?:\u5b58\u5728|\u5982\u6709|\u82e5\u6709|\u5982\u679c\u6709|\u53ef\u9009|(?:\u5199|\u4fdd\u5b58|\u8f93\u51fa)(?:\u5165|\u5230|\u81f3|\u4e3a)?|\u751f\u6210|\u521b\u5efa|\u65b0\u5efa)[\s\uff1a:(\uff08"`*\[]*$
    | \b(?:creat|writ|generat|sav|produc|stor)\w*\s+(?:(?:an?|the|this|your|new|file|output|results?|it|them|to|into|as|in|at)\s+){0,4}[("'`*\[]*$""", re.I | re.X)
ABSENT = re.compile(r"""[\s)\]`'"*,\uff0c\uff09]*(?:file\s+)?[(\uff08]?(?:(?:\u5982\u679c|\u82e5|\u5982|\u4e0d)?\u5b58\u5728 | \u53ef\u9009 | (?:if|when)\s+(?:it\s+)?(?:is\s+)?(?:present|available|exists)\b
    | (?:does\s+not|doesn['\u2019]t)\s+(?:yet\s+)?exist\b | (?:is|may\s+be|might\s+be)\s+(?:missing|absent)\b | optional\b | [^.;|]{0,60}?\bwould\s+be\b)""", re.I | re.X)
MAKES = re.compile(r"\b(?:creat|writ|generat|sav|produc)(?:e|es|ing)\b", re.I)
ITEM = re.compile(r"\s*(?:[-*+]|\d{1,3}[.)]|\||#{1,6})\s")
WORD = re.compile(r"\w[\w.-]*")
IMPORTS = re.compile(r"^[^\S\n]*(?:from|import)\b.*$|\brequire\([^)\n]{1,200}\)|\b(?:from|import)\s*\(?\s*[\"'][^\"'\n]{1,200}[\"']", re.M)
GROUP = re.compile(r"(?<![\w.-])[\w.-]*(?:<[^<>\n]{1,60}>|\$?\{[^{}\n]{1,60}\}|\$\w+|\*)[\w.<>{}*$-]*")  # spec_<action>.yaml stands for several files
GAP = re.compile(r"<[^<>]*>|\$?\{[^{}]*\}|\$\w+|\*")
ABSOLUTE = re.compile(r"[/\\]|[A-Za-z]:[/\\]")  # never looked up: it may name a folder on another computer
PAGE = re.compile(r"/(?!(?:home|users|tmp|var|etc|usr|opt|root|mnt|volumes|srv|private)/)(?:[\w-]+(?:/[\w-]+)*/?)?", re.I)  # /docs/pricing, an address on a website
MODULE = re.compile(r"(?<![\w.])(scripts(?:\.[A-Za-z_]\w*)+)")
DOCUMENT = re.compile(r"(?<![\w-])-*(\w[\w-]*\.md)\b")
BARE = re.compile(r"`([\w.-]+\.(?:py|sh|js|mjs|ts|md|json|txt|csv|ya?ml|html|xsd))`")
TRIGGER = re.compile(r"""  # the usual ways to say when a skill is of use
    \b(?<!not\ )(?:use|used|invoke|load|read|activate|consult)
        (?:\ (?:it|this|only|also|always|proactively|automatically|immediately|right|mainly|primarily|especially|(?:this|the)(?:\ [\w./-]+){0,3}\ (?:skill|guide|playbook|workflow|reference))){0,3}
        (?:\ (?:alone|directly|manually|from)\b[^.;:]{0,40}?)?
        \ (?:for|to|if|before|after|on|during|over|instead|first|any\ ?time|with|in|as)\b
    | \b(?:best|perfect|ideal|great|useful|helpful|handy|suitable|suited|recommended|preferred|meant|intended)\ (?:for|if|in|to)\b | \brun\ (?:once|first|right|immediately)?\ ?(?:before|after)\b
    | \b(?:use|used|applies|applicable|activates?|invoked?|triggers?|load|apply|run|read|relevant|useful|needed|helpful)\b[^.;:]{0,60}?\bwhen(?:ever)?\b
    | \bwhen\ (?:the\ user|a\ user|users|you|your|someone|anyone|an\ agent|asked|(?!missing|existing|being|remaining|pending|during|\w*thing)\w+ing)\b | \b(?:use|load|read|run|invoke)\ at\ (?:the\ )?(?:start|beginning|end|session)\b
    | \bwhenever\b | (?-i:\b(?:WHEN|AFTER|BEFORE)\b) | (?:^|[.:;(\u2014]\s+)when\b | \b(?:typically|usually|normally)\ (?:after|before|when|during)\b
    | \btrigger(?:s|ed)?(?:\ (?:on|for|if|after|by|even|phrases?|key\ ?words?|terms?|words?|include|examples?)\b|:) | \b(?:applies|applicable)\ to\b
    | \b(?:for|or)\ (?:[\w/-]+\ ){0,2}(?:tasks?|requests?|questions?|work)\ (?:about|that|on|involving|like|such\ as)\b
    | (?<!not\ )(?<!use\ )\bfor\b[^.;:]{0,120},\ or\ (?:[\w-]+\ ){0,3}(?:requests|questions)\b
    | \bany\ (?:[\w/.-]+,?\ ){0,7}(?:tasks?|requests?|questions?)\b | \bany\ (?:[\w/.-]+\ ){0,3}work\b
    | (?:["\u201c][^"\u201c\u201d]{2,60}\ [^"\u201c\u201d]{1,60}["\u201d](?:,?\ (?:and|or)\ |[,/;]\ ?)){2}   # words of users, one after the other
    | \bif\ (?:the\ user|a\ user|users|you|someone)\b | \busers?\ (?:asks?|wants?|needs?|says?|mentions?|requests?)\b
    | \buse\ [\w./\ -]{1,80}\ instead\b""", re.I | re.X)
# The Claude API refuses these: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview
RESERVED = re.compile("anthropic|claude", re.I)
TAG = re.compile(r"</?[a-z][\w:.-]*(?:\s[^<>]*)?>|<!--", re.I)
EXECUTABLE = (b"\x7fELF", b"MZ", b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
MAX_LINES, MAX_TOKENS, MAX_FILE, MAX_SKILL = 500, 5000, 1_000_000, 30_000_000
MAX_TWICE = 150  # tokens that stand in a skill a second time
MAX_TEXTS, MAX_COMPARED = 50, 200_000  # reference files that are compared with SKILL.md, and the characters of each
MAX_TOLD = 25  # repetitions and contradictions of one file


@dataclass
class Issue:
    """One problem in one skill."""

    level: str
    code: str
    message: str
    file: str = "SKILL.md"
    line: int | None = None

    def __str__(self) -> str:
        where = f"{self.file}:{self.line}" if self.line else self.file
        return f"{self.level.upper():<7} {self.code} [{one_line(where)}]: {one_line(self.message)}"  # a name from a file begins no line of its own

    def to_dict(self) -> dict[str, Any]:
        return {"level": self.level, "code": self.code, "message": self.message, "file": self.file, "line": self.line}


@dataclass
class Report:
    """The result for one skill folder."""

    path: Path
    name: str | None = None
    description: str = ""
    tokens: int = 0
    lines: int = 0
    issues: list[Issue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(i.level == "error" for i in self.issues)

    def count(self, level: str) -> int:
        return sum(i.level == level for i in self.issues)

    def to_dict(self) -> dict[str, Any]:
        return {"path": str(self.path), "name": self.name, "ok": self.ok, "tokens": self.tokens,
                "lines": self.lines, "issues": [i.to_dict() for i in self.issues]}


def find_skills(paths: list[Path], depth: int = 4) -> list[Path]:
    """Skill folders in the given paths: a skill folder, a SKILL.md file, or folders holding skills."""
    found: list[Path] = []
    for path in paths:
        path = Path(path)
        if path.is_file() and path.name.lower() == "skill.md":
            found.append(path.parent)
        elif (path / "SKILL.md").is_file() or (path / "skill.md").is_file():
            found.append(path)
        elif path.is_dir():
            found.extend(_walk(path, depth))
    unique: dict[Path, Path] = {}
    for item in found:
        unique.setdefault(item.resolve(), item)
    return list(unique.values())


def _walk(root: Path, depth: int) -> list[Path]:
    if depth < 0:
        return []
    out = []
    for child in sorted(root.iterdir()):
        if not child.is_dir() or (child.name.startswith(".") and child.name not in (".agents", ".claude")):
            continue
        if child.name in ("node_modules", "__pycache__", ".git", "venv", ".venv"):
            continue
        if (child / "SKILL.md").is_file() or (child / "skill.md").is_file():
            out.append(child)
        else:
            out.extend(_walk(child, depth - 1))
    return out


def _check_name(name: object, folder: Path, report: Report, line: int | None, reported: bool) -> None:
    def add(code: str, message: str, level: str = "error") -> None:
        report.issues.append(Issue(level, code, message, line=line))

    if not isinstance(name, str) or not name.strip():
        if not reported:
            add("name-missing", "the name field is required" if name in (None, "") else "the name must be text")
        return
    name = unicodedata.normalize("NFKC", name.strip(" \t\n"))  # as the reference tool does, but what only looks like a space stays
    report.name = name
    if len(name) > 64:
        add("name-too-long", f"the name has {len(name)} characters; the limit is 64")
    if name != name.lower():
        add("name-case", "the name must be lowercase")
    if name.startswith("-") or name.endswith("-"):
        add("name-hyphen", "the name must not start or end with a hyphen")
    if "--" in name:
        add("name-hyphens", "the name must not contain two hyphens in a row")
    if not all(c.isalnum() or c == "-" for c in name):
        add("name-characters", "the name may contain only letters, digits and hyphens")
    elif not name.isascii():
        add("name-ascii", "some clients accept only a-z, 0-9 and hyphens in names", "warning")
    if word := RESERVED.search(name):
        add("name-reserved", f"the Claude API keeps the word '{word[0].lower()}' for itself and refuses a skill with it in the name; other clients load it", "warning")
    called = os.path.basename(os.path.abspath(folder))  # "." has a name too
    if unicodedata.normalize("NFKC", called) != name:
        add("name-folder", f"the folder is called '{called}' but the name is '{name}'; they must match")


def _foreign(text: str) -> bool:
    """Whether a text is written in another language than English."""
    letters = [char for char in text if char.isalpha()]
    return sum(char > "\u024f" for char in letters) > 0.2 * len(letters) or (
        len(text) >= 60 and not re.search(r"\b(the|and|with|for|from|of|or)\b", text, re.I))


def _check_description(text: object, report: Report, line: int | None, reported: bool, chosen: bool = True) -> None:
    def add(level: str, code: str, message: str) -> None:
        report.issues.append(Issue(level, code, message, line=line))

    if not isinstance(text, str) or not text.strip():
        if not reported:
            add("error", "description-missing", "the description field is required" if text in (None, "") else "the description must be text")
        return
    whole, text = len(text), text.strip()
    report.description = text
    if len(text) > 1024:
        add("error", "description-too-long", f"the description has {len(text)} characters; the limit is 1024")
    elif whole > 1024:  # the line break at the end of a | block, for one
        add("info", "description-too-long", f"the description has {len(text)} characters, and {whole} with the white space at its ends, which the reference tool "
                                            "skills-ref counts too; the limit is 1024")
    if tag := TAG.search(text):
        add("warning", "description-tags", f"the Claude API refuses a description with a tag in it, such as {tag[0][:40]}; write it without the angle brackets")
    if sum(3 if unicodedata.east_asian_width(char) in "WF" else 1 for char in text) < 60:  # a Chinese character says more than a letter
        add("warning", "description-short", "a description this short gives agents little to decide when to use the skill")
    named = report.name and re.search(rf"\buse {re.escape(report.name)} (?:for|to|when|if|as)\b", text, re.I)
    if chosen and not TRIGGER.search(text) and not named and not _foreign(text):
        add("warning", "description-trigger", "say when to use the skill (for example 'Use when ...'); agents choose skills by the description alone")
    if re.match(r"^(i|we)\b|^(this skill|helps)\b", text, re.I):
        add("info", "description-wording", "start with what the skill does ('Reviews ...', 'Builds ...'); the description is read next to many others")


def inside(folder: Path, path: Path) -> bool:
    """Whether a path is in the folder once its links are followed. Nothing else is read, so a skill made by a
    stranger cannot put other files of this computer into a report."""
    return folder.resolve() in path.resolve().parents


def _there(path: Path) -> bool:
    try:
        return path.exists()
    except (OSError, ValueError):  # a name that no file can have
        return False


def _real(path: Path) -> Path:
    """The path with its links followed. Unlike resolve() it also works when links point at each other."""
    try:
        return Path(os.path.realpath(path))
    except OSError:  # longer than Windows allows
        return Path(os.path.abspath(path))


def _target(match: re.Match[str], base: Path) -> str:
    """The file a link names, without the anchor and with %20 and the like read as characters."""
    target = str(match.group(match.lastindex or 0)).split("#")[0]
    if ABSOLUTE.match(target):
        return target
    if match.re is MENTION and not _there(base / target):
        whole = str(re.compile(r"[^`\n]+").findall(match.string, match.start(), match.start() + 255)[0])  # up to the end of the code
        in_code = match.string[match.start() + len(whole):match.start() + len(whole) + 1] == "`"
        spaced = in_code and "." not in target.rsplit("/", 1)[-1] and re.fullmatch(r"[\w ./()-]+ [\w ()-]+\.\w{1,5}", whole)
        return whole.strip() if spaced or _there(base / whole.strip()) else target
    return target if _there(base / target) else unquote(target).replace("\0", "")


def _sentence(text: str) -> str:
    """The part of the last sentence of a text."""
    return re.split(r"(?<=[.!?])\s+(?=[A-Z])", text)[-1]


@lru_cache(maxsize=1)  # asked once for every path of a line, and a line can be long
def _other_skills(before: str, line: str) -> bool:
    """Whether a line, or what stands above it, is about other skills or about skills in general."""
    return bool(OTHER_SKILLS.search(f"{before}\n{line}"))


def _elsewhere(line: str, match: re.Match[str], before: str, in_code: bool) -> bool:
    """Whether the text around a path says that it is not a file of the skill, or that the file need not be there."""
    if PATTERN.match(line, match.end()) or STAND_IN.search(match[1]):
        return True  # a pattern or a placeholder
    said = _sentence(f"{before[-200:]}\n{line[max(0, match.start() - 300):match.start()]}")
    if OF_ANOTHER.search(said) or PROMISED.search(said) or INTO.search(said) or ABSENT.match(line[match.end():match.end() + 80]) or _other_skills(before, line):
        return True
    # words with a slash between them, such as assets/variants
    return not in_code and "." not in match[1].rsplit("/", 1)[-1] and not line.startswith("/", match.end())


def _home(folder: Path) -> Path | None:
    """The repository that a skill lies in."""
    return next((place for place in (folder, *folder.parents) if _there(place / ".git")), None)


def _references(body: str, folder: Path, report: Report, body_line: int) -> set[Path]:
    """Local files the body points to; report the ones that are missing or outside the skill."""
    referenced: set[Path] = set()
    for match in MODULE.finditer(body):
        module = folder / (match.group(1).replace(".", "/") + ".py")
        if _there(module):
            referenced.add(module.resolve())
    names = set(BARE.findall(body)) | set(DOCUMENT.findall(body))
    if names:
        for path in folder.rglob("*"):
            if path.is_file() and path.name in names and path.name != "SKILL.md":
                referenced.add(path.resolve())
    root = folder.resolve()
    fence = ""
    reported: set[str] = set()
    lines = body.split("\n")
    start = 0  # of the paragraph
    lead = ""  # the line that introduces a list, a table or a block of code
    home = _home(root)
    around = [place for place in root.parents if home and home in (place, *place.parents)]
    in_place = home is not None and any(part.startswith(".") for part in root.relative_to(home).parts)  # .claude/skills and the like

    @cache
    def neighbours() -> set[str]:
        return {path.parent.name for path in root.parent.glob("*/SKILL.md")}

    @cache
    def named(start: int) -> list[Path]:
        """The skills next to this one that a paragraph names."""
        end = next((at for at in range(start, len(lines)) if not lines[at].strip()), len(lines))
        return [root.parent / name for name in neighbours() & set(re.findall(r"[a-z0-9][a-z0-9-]*", "\n".join(lines[start:end])))]

    @cache
    def holding(start: int, top: str) -> list[Path]:
        """Those of them that have such a folder. A paragraph can name many skills and many files."""
        return [skill for skill in named(start) if _there(skill / top)]

    @cache
    def own() -> set[str]:
        """Every end of the path of every file, of references/a/scripts/x.py also scripts/x.py, and how references/01-intro.md begins."""
        paths = [path.relative_to(folder).parts for path in folder.rglob("*")]
        return {"/".join(parts[at:]) for parts in paths for at in range(len(parts))} | {
            "/".join((*parts[:-1], begin[0])) for parts in paths if (begin := re.match(r"[A-Za-z]*\d+(?=[-_. ])", parts[-1]))}

    @cache
    def leads() -> list[str | None]:
        """For each line in a block of code the line that introduces the block, for every other line nothing."""
        found: list[str | None] = []
        fence, lead = "", ""
        for line in lines:
            marker = FENCE.match(line)
            found.append(lead if fence else None)
            if marker and not fence:
                fence = marker[1]
            elif marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = ""
            elif not fence and line.strip():
                lead = line
        return found

    @cache
    def written(target: str) -> bool:
        """Whether a command of the skill writes the file."""
        return any(INTO.search(line[:at]) for line in lines if (at := line.find(target)) > 0)

    @cache
    def promised(target: str) -> int | None:
        """The line that says that a file may be missing or that the skill writes it."""
        name = target.rstrip("/").rsplit("/", 1)[-1]
        alone = re.compile(rf"(?<![\w-]){re.escape(name)}(?![\w-])")
        for at, lead in enumerate(leads()):
            if name not in lines[at]:
                continue
            for found in alone.finditer(lines[at]):
                before = lines[at][max(0, found.start() - 300):found.start()]
                before = before[:len(before) - len(re.findall(r"\[?[^\s\[(]*$", before)[0])]  # without the folder and the bracket of a link
                if INTO.search(before) or (MAKES.search(lead) if lead is not None else PROMISED.search(_sentence(before)) or ABSENT.match(lines[at][found.end():found.end() + 80])):
                    return body_line + at
        return None

    for at, line in enumerate(lines):
        number = body_line + at
        before = lines[at - 1] if at else ""
        if ITEM.match(line) and not fence:  # what stands above an item belongs to it only when it introduces the list
            before = lead if lead.rstrip().endswith(":") else ""
        elif line.strip():
            lead = line
        else:
            start = at + 1

        def add(level: str, code: str, message: str, line: int = number) -> None:
            report.issues.append(Issue(level, code, message, line=line))

        marker = FENCE.match(line)
        if marker and not fence:
            fence = marker[1]
            continue
        if marker and marker[1].startswith(fence) and not marker[2].strip():
            fence = ""
            continue
        text = line if fence else CODE.sub(lambda code: "\0" * len(code[0]), line)  # code that shows a link is not a link
        links = [] if fence else [*LINK.finditer(text), *IMAGE.finditer(text)]
        for link in links:  # their targets are checked as links
            line = line[:link.start()] + " " * len(link[0]) + line[link.end():]
        for explicit, matches in ((True, links), (False, MENTION.finditer(line))):
            for match in matches:
                target = _target(match, folder)
                absolute = ABSOLUTE.match(target)
                if not target or (re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) and not absolute):
                    continue
                if explicit and "/" not in target and "." not in target:
                    continue  # a placeholder such as [Title](URL), not a file
                if target in reported or (explicit and BLANK.fullmatch(target) and not _there(folder / target)):
                    continue
                if fence and re.match(r"[^\s)]*\]?\)|[^\s\]]*\]\(", line[match.end():]) and re.search(r"\[[^\[\]]*$|\]\($", line[:match.start()]):
                    continue  # a code block that shows what a link looks like
                if absolute:
                    if PAGE.fullmatch(target):
                        continue
                    add("error", "absolute-path", f"{target} is an absolute path; use a path relative to the skill folder")
                    reported.add(target)
                    continue
                resolved = _real(folder / target)
                within = resolved == root or root in resolved.parents
                if within and _there(resolved):
                    referenced.add(resolved)
                    continue
                if not within and _there(resolved):
                    add("warning", "path-outside", f"{target} lies outside the skill folder and is missing when the skill is installed alone")
                elif not within:
                    add("error", "path-outside", f"{target} points outside the skill folder, and nothing is there")
                elif explicit and (promise := promised(target)):
                    add("info", "missing-file", f"{target} is not in the skill; line {promise} says that it may be missing or that the skill writes it")
                elif explicit:
                    add("error", "missing-file", f"{target} does not exist")
                elif _elsewhere(line, match, before, text[match.start()] == "\0" or (bool(fence) and not target.startswith("references/"))) or (
                        target in own() or written(target) or _there(folder / f"{target.rpartition('.')[0]}.py") or any(_there(skill / match[1]) for skill in holding(start, match[1].split("/")[0]))):
                    continue  # in a folder of the skill, a function of a script, or a file of the skill next to this one
                elif outside := next((place for place in around if _there(place / target)), None):
                    if in_place:
                        continue  # a skill for the work on this repository
                    add("info", "missing-file", f"{target} is not in the skill but in {outside.relative_to(home or outside).as_posix()}/; it is missing when the skill is installed alone")
                elif target.startswith("references/") or target.split("/")[0] in own():
                    add("warning" if target.startswith("references/") else "info", "missing-file", f"{target} is mentioned but is not in the skill; if it belongs elsewhere, say where")
                elif (top := target.split("/")[0]) not in reported:  # scripts/ and assets/ are also folders of the projects that skills work on
                    add("info", "missing-folder", f"{target} is mentioned, but the skill has no folder {top}/; nothing is wrong when it belongs to the project that the skill works on")
                    reported.add(top)
                reported.add(target)
    return referenced


def _fits(name: str, fixed: list[str]) -> bool:
    """Whether a name consists of these parts in this order, with anything between them."""
    first, last = fixed[0], fixed[-1]
    at, end = len(first), len(name) - len(last)
    if at > end or not (name.startswith(first) and name.endswith(last)):
        return False
    for part in filter(None, fixed[1:-1]):
        at = name.find(part, at, end) + len(part)
        if at < len(part):
            return False
    return True


def _known(folder: Path, referenced: set[Path]) -> set[Path]:
    """The files that an agent comes across: those that SKILL.md or the description for a client names, and those that
    these files name, import or read in their turn."""
    root = folder.resolve()
    files = [path for path in sorted(root.rglob("*")) if path.is_file() and inside(root, path)]
    named: dict[str, set[Path]] = {}
    for path in files:
        named.setdefault(path.name, set()).add(path)
        if path.suffix in (".py", ".js", ".mjs", ".cjs", ".ts"):
            named.setdefault(f"import {path.stem}", set()).add(path)
    spaced = [name for name in named if " " in name and not name.startswith("import ")]
    known = {path.resolve() for path in referenced}
    queue = [path for path in files if path in known or path.parent in known or path.parent == root / "agents" or path == root / "SKILL.md"]
    known.update(queue)
    while queue:
        path = queue.pop()
        if path.stat().st_size > MAX_FILE:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        said = {word.rstrip(".-") for word in WORD.findall(text)}
        said |= {f"import {word}" for line in IMPORTS.findall(text) for word in re.findall(r"\w[\w-]*", line)}
        said |= {f"import {module.rsplit('.', 1)[-1]}" for module in MODULE.findall(text)}
        found = {file for name in (*(said & named.keys()), *(name for name in spaced if name in text)) for file in named[name]}
        for group in sorted(set(GROUP.findall(text)))[:100]:
            fixed = GAP.split(group.rstrip("."))  # the full stop of a sentence is no part of a name
            if len(re.escape("".join(fixed))) > 5:
                found |= {file for file in files if _fits(file.name, fixed)}
        queue += found - known
        known |= found
    return known


def _check_files(folder: Path, referenced: set[Path], report: Report) -> None:
    root = folder.resolve()
    home = _home(root)
    known = _known(folder, referenced)
    total = 0
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder).as_posix()
        if "__pycache__" in path.parts or path.suffix in (".pyc", ".pyo"):
            continue
        if path.is_symlink():
            if not path.exists():
                report.issues.append(Issue("warning", "symlink-broken", "the link points at nothing", rel))
                continue
            target = path.resolve()
            if root in target.parents:
                continue
            if home and home in target.parents and home != root and not os.path.isabs(os.readlink(path)):
                report.issues.append(Issue("warning", "symlink-outside", f"the link leads to {target.relative_to(home).as_posix()}, outside the skill folder, and is broken when the skill is installed alone", rel))
            else:
                report.issues.append(Issue("error", "symlink-outside", f"the link points outside the skill folder ({target})", rel))
            continue
        if not path.is_file():
            continue
        size = path.stat().st_size
        total += size
        if size > MAX_FILE:
            report.issues.append(Issue("warning", "large-file", f"{size:,} bytes; large files slow down installs and reviews", rel))
        with path.open("rb") as handle:
            head = handle.read(4)
        if head.startswith(EXECUTABLE):
            report.issues.append(Issue("warning", "binary-executable", "a compiled program cannot be reviewed before it runs; ship source scripts", rel))
        elif size <= MAX_COMPARED and rel.lower() != "skill.md":
            _check_unseen(path.read_bytes(), rel, report)
        top = rel.split("/")[0]
        direct = rel.count("/") == 1 and path.name != "__init__.py"
        if top in SKILL_DIRS and direct and path.resolve() not in known and not re.match(r"(?:test_.*|conftest|.*[_.-]test)\.\w+$", path.name):
            report.issues.append(Issue("info", "unreferenced-file", "SKILL.md does not mention this file, so agents will not know when to read it", rel))
        if top == "references" and path.suffix == ".md" and path.resolve() in referenced:
            text = path.read_text(encoding="utf-8", errors="replace")
            for match in LINK.finditer(text):
                linked = _target(match, path.parent)
                if linked and not re.match(r"[a-z][a-z0-9+.-]*:", linked, re.I) and not ABSOLUTE.match(linked) and _there(path.parent / linked):
                    report.issues.append(Issue("info", "nested-reference", f"links on to {linked}; keep references one level deep from SKILL.md", rel))
                    break
    if total > MAX_SKILL:
        report.issues.append(Issue("warning", "large-skill", f"all files together have {total:,} bytes; the Claude API takes skills of up to 30 MB"))


def _check_unseen(raw: bytes, rel: str, report: Report) -> None:
    """Text that a reader cannot see. In programs only what shows a line in another way than it runs."""
    prose = Path(rel).suffix.lower() in (".md", ".txt")
    try:
        text = raw.decode("utf-8", errors="ignore" if prose else "strict")
    except UnicodeDecodeError:
        return  # no text
    places = [i for i in unseen(text) if prose or TAGS.match(text, i) or TURNS.match(text, i)]
    if not places:
        return
    line = text.count("\n", 0, places[0]) + 1
    number = f"{len(places):,} invisible character{'' if len(places) == 1 else 's'}"
    if hidden := said(text):
        report.issues.append(Issue("error", "hidden-text", f"{number} that a model reads as {_quoted(hidden)}", rel, line))
        return
    signs = ", ".join(sorted({f"U+{ord(text[i]):04X}" for i in places})[:3])
    does = "they show the text in another order than it is read" if TURNS.search(text) else "a model reads what a reviewer cannot see"
    report.issues.append(Issue("warning", "hidden-text", f"{number} ({signs}); {does}", rel, line))


def _quoted(text: str) -> str:
    return f'"{text}"' if len(text) <= 80 else f'"{text[:77].rstrip()}..."'


def _check_texts(body: str, body_line: int, line: int | None, folder: Path, referenced: set[Path], report: Report) -> None:
    """What stands in SKILL.md twice or against each other, and what a reference file repeats or contradicts."""
    own = [*consistency.passages(" ".join(report.description.split()), "the description", line or 1),
           *consistency.passages(body[:MAX_COMPARED], "SKILL.md", body_line)]
    texts = [path for path in sorted(referenced) if path.suffix == ".md" and path.is_file() and inside(folder, path) and path.stat().st_size <= MAX_COMPARED]
    twice = 0
    for path in (None, *texts[:MAX_TEXTS]):
        file, found, known = "SKILL.md", own, 0
        if path is not None:
            file = path.relative_to(folder.resolve()).as_posix()
            found, known = [*own, *consistency.passages(path.read_text(encoding="utf-8", errors="replace"), file)], len(own)
        told: list[Issue] = []
        for repeat in consistency.repeats(found, known):
            twice += estimate_tokens(" ".join(passage.text for passage in repeat.again))
            longest = max((passage.text for passage in repeat.again), key=len)
            told.append(Issue("info", "repeated-text", f"{'the same' if repeat.same else 'almost the same'} as {_place(repeat.first, file)}: {_quoted(longest)}",
                              file, repeat.again[0].line))
        for pair in consistency.contradictions(found, known):
            there = f"{_place(pair.earlier, file)}, {_quoted(pair.earlier.text)}"
            told.append(Issue("warning", "contradiction", f"contradicts {there}: {_quoted(pair.later.text)}", file, pair.later.line) if pair.together else
                        Issue("info", "contradiction", f"another rule than {there}: {_quoted(pair.later.text)}; say when each of them holds", file, pair.later.line))
        report.issues += told[:MAX_TOLD]
        if len(told) > MAX_TOLD:
            report.issues.append(Issue("info", "repeated-text", "one more repetition or contradiction" if len(told) == MAX_TOLD + 1 else f"{len(told) - MAX_TOLD:,} more repetitions and contradictions", file))
    if twice > MAX_TWICE:
        report.issues.append(Issue("warning", "repeated-text", f"about {twice:,} tokens stand in this skill twice; say each thing in one place, so that it is paid for and corrected once"))


def _place(passage: consistency.Passage, file: str) -> str:
    if passage.file == "the description":
        return passage.file
    return f"line {passage.line}" if passage.file == file else f"line {passage.line} of {passage.file}"


def _check_evals(folder: Path, name: str | None, report: Report) -> None:
    """Test cases as the guide of agentskills.io describes them. They are no part of the specification, so nothing here is an error."""
    path = folder / "evals" / "evals.json"
    if not path.exists() or not inside(folder, path):
        return
    rel = "evals/evals.json"

    def add(code: str, message: str, level: str = "warning") -> None:
        report.issues.append(Issue(level, code, message, rel))

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        add("evals-json", f"not valid JSON: {error}")
        return
    if not isinstance(data, dict) or not isinstance(data.get("evals"), list) or not data["evals"]:
        add("evals-format", "not in the format of the evaluation guide, an object with a list of test cases called 'evals'; tools made for that format cannot use it", "info")
        return
    if name and data.get("skill_name") not in (None, name):
        add("evals-skill-name", f"skill_name is '{data.get('skill_name')}' but the skill is '{name}'")
    seen: list[object] = []
    for index, case in enumerate(data["evals"], 1):
        label = f"eval {case.get('id', index) if isinstance(case, dict) else index}"
        if not isinstance(case, dict):
            add("evals-format", f"{label} is not an object")
            continue
        if case.get("id") in seen:
            add("evals-id", f"{label}: the id is used twice")
        seen.append(case.get("id"))
        if not isinstance(case.get("prompt"), str) or not case["prompt"].strip():
            add("evals-prompt", f"{label} has no prompt")
        if not isinstance(case.get("expected_output"), str) or not case["expected_output"].strip():
            add("evals-expected", f"{label} does not describe the expected output")
        files = [] if case.get("files") is None else case["files"]
        if not isinstance(files, list) or not all(isinstance(f, str) for f in files):
            add("evals-files", f"{label}: files must be a list of paths")
            files = []
        for item in files:
            file = item.replace("\0", "")
            places = [] if ABSOLUTE.match(file) else [_real(base / file) for base in (folder, path.parent)]  # both are in use
            within = [place for place in places if folder.resolve() in place.parents]
            if any(map(_there, within)):
                continue
            if places and places[0] in within:
                add("evals-file", f"{label}: {item} does not exist")
            else:
                add("evals-file-outside", f"{label}: {item} is outside the skill folder")
        assertions = case.get("assertions")
        if assertions is None:
            add("evals-assertions", f"{label} has no assertions yet", "info")
        elif not isinstance(assertions, list) or not all(isinstance(a, str) and a.strip() for a in assertions):
            add("evals-assertions", f"{label}: assertions must be a list of non-empty strings")


def validate_skill(folder: Path) -> Report:
    """Check one skill folder."""
    folder = Path(folder)
    report = Report(folder)
    skill_md = folder / "SKILL.md"
    if not skill_md.exists():
        if (folder / "skill.md").exists():
            skill_md = folder / "skill.md"
            report.issues.append(Issue("warning", "file-name", "name the file SKILL.md; some clients look only for that name", "skill.md"))
        else:
            report.issues.append(Issue("error", "missing-skill-md", "the folder has no SKILL.md"))
            return report
    if not inside(folder, skill_md):
        report.issues.append(Issue("error", "symlink-outside", f"the link points outside the skill folder ({skill_md.resolve()}), so it was not read", skill_md.name))
        return report
    raw = skill_md.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        text = raw.decode("utf-8", errors="replace")
        report.issues.append(Issue("error", "encoding", "the file is not UTF-8 text; save it as UTF-8",
                                   line=raw.count(b"\n", 0, error.start) + 1))
    _check_unseen(raw, "SKILL.md", report)
    parsed = parse(text)
    data = parsed.data
    unknown = dict.fromkeys(key for key in data if key not in ALLOWED)
    nested = set(parsed.nested)
    for number, message in parsed.problems:
        if parsed.owner(number) in unknown and (number, message) in nested:
            continue  # the field itself is reported
        report.issues.append(Issue("error", "front-matter", message, line=number))
    for number, message in parsed.notes:
        if parsed.owner(number) in unknown:
            continue
        report.issues.append(Issue("warning", "front-matter-style", message, line=number))
    for number, message in parsed.remarks:
        report.issues.append(Issue("info", "front-matter-style", message, line=number))
    reported = {parsed.owner(number) for number, _ in parsed.problems}  # one message for one mistake
    if parsed.unread:
        reported |= {"name", "description"}  # nobody knows whether they are there
    for key in unknown:
        spaces = f"; its name holds {signs(found)}, which looks like a space" if (found := SPACES.findall(key)) else ""
        report.issues.append(Issue("error", "unknown-field", f"'{key}' is not a field of the Agent Skills specification{spaces}", line=parsed.lines.get(key)))
    _check_name(data.get("name"), folder, report, parsed.lines.get("name"), "name" in reported)
    chosen = str(data.get("disable-model-invocation")).lower() != "true"  # such a skill is started by a person
    _check_description(data.get("description"), report, parsed.lines.get("description"), "description" in reported, chosen)
    compatibility = data.get("compatibility")
    if compatibility is not None and "compatibility" not in reported and (
            not isinstance(compatibility, str) or not 1 <= len(compatibility.strip()) <= 500):
        report.issues.append(Issue("error", "compatibility", "compatibility must be text of 1 to 500 characters", line=parsed.lines.get("compatibility")))
    metadata = data.get("metadata")
    if metadata is not None and not isinstance(metadata, dict) and "metadata" not in reported:
        report.issues.append(Issue("error", "metadata", "metadata must be a mapping of keys to text values", line=parsed.lines.get("metadata")))
    for key in ("license", "allowed-tools"):
        value = data.get(key)
        if key in data and key not in reported and (not isinstance(value, str) or not value.strip()):
            report.issues.append(Issue("error", key, f"{key} must be non-empty text", line=parsed.lines.get(key)))
    tools = data.get("allowed-tools")
    if isinstance(tools, str) and "," in re.sub(r"\([^()]*\)", "", tools):
        report.issues.append(Issue("warning", "allowed-tools", "the specification puts spaces between the tools, not commas; a client may take a comma for a part of the name", line=parsed.lines.get("allowed-tools")))
    body = parsed.body
    report.lines = len(body.splitlines())
    report.tokens = estimate_tokens(body)
    if not body.strip():  # the specification asks for nothing there, and its reference tool takes such a skill
        report.issues.append(Issue("warning", "empty-body", "the skill has no instructions after the front matter"))
    if report.lines > MAX_LINES:
        report.issues.append(Issue("warning", "long-body", f"{report.lines} lines; keep SKILL.md under {MAX_LINES} and move details to references/"))
    if report.tokens > MAX_TOKENS:
        report.issues.append(Issue("warning", "large-body", f"about {report.tokens:,} tokens are loaded on every use; aim for under {MAX_TOKENS:,}"))
    referenced = _references(body, folder, report, parsed.body_line)
    _check_files(folder, referenced, report)
    _check_texts(body, parsed.body_line, parsed.lines.get("description"), folder, referenced, report)
    _check_evals(folder, report.name, report)
    return report


def validate(paths: list[Path]) -> list[Report]:
    """Check every skill found in the paths, including name clashes between them and descriptions that say the same."""
    reports = [validate_skill(folder) for folder in find_skills([Path(p) for p in paths])]
    by_name: dict[str, list[Report]] = {}
    by_description: dict[frozenset[str], list[Report]] = {}
    for report in reports:
        if report.name:
            by_name.setdefault(report.name, []).append(report)
        if said := consistency.content(report.description):
            by_description.setdefault(said, []).append(report)
    for name, same in by_name.items():
        if len(same) > 1:
            for report in same:
                others = ", ".join(str(r.path) for r in same if r is not report)
                report.issues.append(Issue("error", "name-clash", f"'{name}' is also the name of {others}; an agent can load only one of them"))
    for same in by_description.values():
        for report in same:
            if others := ", ".join(dict.fromkeys(r.name or str(r.path) for r in same if r.name != report.name)):
                report.issues.append(Issue("warning", "description-clash", f"{others} has the same description; agents choose by it alone, so say what sets the two apart"))
    return reports
