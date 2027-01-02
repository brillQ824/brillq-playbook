"""Front matters made at random and damaged at random, read by PyYAML and by brillQ Playbook.

The library has a parser of its own for the part of YAML that the specification needs. PyYAML is a full one.
"""

from __future__ import annotations

import collections
import random
import re

import yaml

from brillq_playbook.frontmatter import parse

KEYS = ["name", "description", "license", "metadata", "version", "a b", "x-y", "a.b/c", '"q k"', "'s k'", "k1", "\u00e9"]
WORDS = ["Reads", "files", "a:b", "http://x.y/z", "it's", 'say "hi"', "50%", "a#b", "-x", "(one)", "two,three", "x=y", "\u00e9", "1.0", "true", "2026-01-02",
         "~", "C:\\dir", "@me", "*", "&", "!", "{x}", "[y]", "a]", "b}", "what?", "::", "-", "?", "a\u00a0b", "\u3000x", "50\u202f%"]
SHORT = ["b", "1.0", '"x, y"', "'z'", "a b", "c:d", "x.y"]
ODD = "\u00a0\u2003\u3000\ufeff\u0085\u2028\u2029\x0b\x0c\x1b\x7f\x92"  # they look like a space, end a line for some parsers only, or may not stand in YAML
DAMAGE = [*" \t\n:#-'\"{}[],|>&*?!%@`\\", ": ", " #", "\n  ", "- ", *ODD]
ALONE = re.compile(r"(?:^|[\s{,])[?-](?=[\s,}]|$)", re.MULTILINE)  # a key after "?", which YAML allows, or a lone "-" in braces, which only PyYAML takes


SAME, LISTS, LISTS_NOT, BOTH = "read the same by both", "with a list or a deeper mapping, and reported", "with a list or a deeper mapping, and not reported", "refused by both"
OURS_UNUSUAL = "refused by the library only, with a tag, an anchor, a key twice, a lone ? or - or a sign that parsers of YAML 1.1 and 1.2 read differently"
OURS, PYYAML = "refused by the library only", "refused by PyYAML only"
OTHERWISE = "read differently"
OUTCOMES = (SAME, BOTH, LISTS, OURS_UNUSUAL, LISTS_NOT, OURS, PYYAML, OTHERWISE)


class Once(yaml.BaseLoader):
    """PyYAML takes the last of two equal keys; YAML forbids them."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict:
        names = [self.construct_object(key, deep=True) for key, _ in node.value]
        if len(set(map(str, names))) != len(names):
            raise yaml.YAMLError("a key stands there twice")
        return super().construct_mapping(node, deep)


class Writer:
    def __init__(self, seed: int) -> None:
        self.random = random.Random(seed)

    def words(self, number: int = 0) -> str:
        return " ".join(self.random.choice(WORDS) for _ in range(number or self.random.randint(1, 5)))

    def scalar(self, indent: int, in_braces: bool = False) -> str:
        """A value: plain, in one of the two quotes, over several lines, as a block, empty or with a comment."""
        kind, pad, words = self.random.random(), " " * (indent + self.random.randint(1, 3)), self.words
        quoted = words().replace("\\", "\\\\").replace('"', '\\"')
        if kind < 0.35:
            return words()
        if kind < 0.5:
            return f'"{quoted}"'
        if kind < 0.62:
            return "'" + words().replace("'", "''") + "'"
        if kind < 0.72:
            return f"{words()}\n{pad}{words()}"
        if kind < 0.8:
            return f'"{quoted}\n{pad}more "'
        if kind < 0.9 and not in_braces:
            return self.random.choice(["|", ">", "|-", ">-", "|+", ">+"]) + f"\n{pad}{words()}\n{pad}{words()}"
        return "" if kind < 0.94 else words() + self.random.choice([" # note", "# note", f"\n{pad}\n{pad}{words()}"])

    def braces(self, indent: int, depth: int = 0) -> str:
        """A mapping in braces, or now and then a list in brackets."""
        choice = self.random.choice
        if self.random.random() > 0.9:
            return "[" + ", ".join(choice(["a", "b c", '"d"']) for _ in range(self.random.randint(0, 3))) + "]"

        def gap() -> str:
            return choice(["", " ", " ", " ", "\n" + " " * (indent + self.random.randint(0, 3)), " # c\n  "])

        parts = []
        for _ in range(self.random.randint(0, 4)):
            value = (self.braces(indent, depth + 1) if self.random.random() < 0.08 and depth < 2 else
                     self.scalar(indent, in_braces=True) if self.random.random() < 0.3 else choice(SHORT))
            parts.append(f"{gap()}{choice(KEYS)}{choice(['', '', '', ' '])}:{choice([' ', ' ', ' ', '', '  '])}{value}{gap()}")
        return "{" + ",".join(parts) + choice(["", "", "", ","]) + gap() + "}"

    def front_matter(self) -> str:
        lines = []
        for key in self.random.sample(KEYS, self.random.randint(1, 4)):
            kind = self.random.random()
            if kind < 0.55:
                lines.append(f"{key}:{self.random.choice([' ', ' ', ' ', '  '])}{self.scalar(0)}")
            elif kind < 0.8:
                lines.append(f"{key}: {self.braces(0)}{self.random.choice(['', '', '', ' # note', ' '])}")
            elif kind < 0.97:
                width = self.random.randint(1, 4)
                lines.append(f"{key}:\n" + "\n".join(f"{' ' * width}{inner}: {self.scalar(width) if self.random.random() < 0.85 else self.braces(width)}"
                                                     for inner in self.random.sample(KEYS, self.random.randint(1, 3))))
            else:
                lines.append(f"{key}:\n  - {self.words(1)}\n  - b")
            if self.random.random() < 0.05:
                lines.append(self.random.choice(["# a comment", "", "  # c"]))
        return "\n".join(lines)

    def damaged(self, text: str) -> str:
        """The same with none, one or two characters taken out, put in or swapped."""
        for _ in range(self.random.choice([0, 0, 1, 1, 2])):
            at, kind = self.random.randrange(len(text) + 1), self.random.random()
            text = (text[:at] + text[at + 1:] if kind < 0.4 else text[:at] + self.random.choice(DAMAGE) + text[at:] if kind < 0.8 else
                    text[:at] + text[at + 1:at + 2] + text[at:at + 1] + text[at + 2:])
        return text


def flat(data: object) -> bool:
    """Texts, and mappings of texts: all that the specification has in a front matter."""
    return isinstance(data, dict) and all(isinstance(value, str) or (isinstance(value, dict) and all(isinstance(inner, str) for inner in value.values()))
                                          for value in data.values())


def unusual(text: str) -> bool:
    """YAML that a skill does not need and that the library refuses: tags, anchors, a key that stands there twice or after "?",
    a line break that YAML 1.2 has no more, and a lone = or <<, which mean something of their own in YAML 1.1 only."""
    if ALONE.search(text) or re.search("[\x85\u2028\u2029]", text) or any(isinstance(token, (yaml.TagToken, yaml.AnchorToken, yaml.AliasToken)) for token in yaml.scan(text)):
        return True
    try:
        yaml.load(text, Once)
        yaml.safe_load(text)  # stops at = and at <<
    except yaml.YAMLError:
        return True
    except ValueError:  # an impossible date, which is a text like any other here
        pass
    return False


def compare(job: tuple[int, int]) -> dict[str, int]:
    """Counts for ``number`` front matters made from a seed."""
    seed, number = job
    writer, counts = Writer(seed), collections.Counter[str]()
    while counts.total() < number:
        text = writer.damaged(writer.front_matter())
        if not text.strip() or any(line.rstrip() in ("---", "...") or line.startswith(("--- ", "... ")) for line in text.split("\n")):
            continue  # its end would be somewhere else
        try:
            theirs = yaml.load(f"---\n{text}\n", yaml.BaseLoader) or {}  # reads every value as a text
        except (yaml.YAMLError, ValueError):
            theirs = None
        read = parse(f"---\n{text}\n---\n")
        if theirs is None:
            counts[BOTH if read.problems else PYYAML] += 1
        elif not flat(theirs):
            counts[LISTS if read.problems else LISTS_NOT] += 1
        elif read.problems:
            counts[OURS_UNUSUAL if unusual(text + "\n") else OURS] += 1
        else:
            counts[SAME if read.data == theirs else OTHERWISE] += 1
    return dict(counts)
