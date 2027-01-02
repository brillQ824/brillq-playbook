"""Instructions that stand in a skill twice, and instructions that contradict each other.

A skill is read on every use. What stands in it twice is paid for twice, and when one of the two places is corrected,
the other one keeps the former rule. Of two rules that contradict each other a model follows one, and nobody can tell
which.

Nothing here understands the text. Two passages are the same when their words are, or all but a few. Two rules
contradict each other when they speak of the same thing in the same words, and one of them asks for it and the other one
forbids it, or the two decide it differently: with another number, another language or format, another tool for the same
purpose. That finds what was pasted twice and what was corrected in one place only. Whatever can be an exception is left
out: another condition, an example, a quotation.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from functools import lru_cache
from itertools import islice, pairwise
from typing import NamedTuple

FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*)$")  # the signs at its end are no part of it
ITEM = re.compile(r"^\s*(?:[-*+\u2022]|\d{1,3}[.)])\s+(?:\[[ xX]\]\s+)?")
RULER = re.compile(r"^[\s|:-]+$")
CODE = re.compile(r"(`[^`\n]+`)")
LINK = re.compile(r"!?\[([^\]\n]{0,300})\]\([^)\s]{0,500}(?:\s[^)\n]{0,200})?\)")
MARKS = re.compile(r"\*{1,3}|(?<!\w)_{1,3}(?=\S)|(?<=\S)_{1,3}(?!\w)|<!--.{0,2000}?-->|</?\w[^>\n]{0,100}>")
SENTENCE = re.compile(r"(?<=[.!?\u3002\uff01\uff1f])[\"')\]`]*\s*(?<=[\s\u3002\uff01\uff1f])(?=\S)")
WIDE = "\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff"  # kana and Chinese characters, each counted as half a word
WORD = re.compile(rf"[{WIDE}]|[^\W_](?:[^\W{WIDE}]|[./:@'\u2019+#-](?=[\w+#]))*|[$<{{][\w-]+")
LEAST = 10  # words that have to stand there twice to be told
SHORT = 3  # the same for a whole item or paragraph that stands twice in one list or under one heading
ALIKE = 0.8  # share of the pairs of neighbouring words that two passages have in common
SEVERAL = 20  # earlier places of the same words that are looked at
PAIRS = 300_000  # bans and demands that are compared, so that a file made to be slow is not
LONGEST = 400  # characters of a rule


@dataclass(frozen=True)
class Passage:
    """A sentence, an item of a list, a row of a table or a block of code."""

    text: str
    words: tuple[str, ...]
    line: int
    file: str
    kind: str = "text"
    under: tuple[str, ...] = ()  # the headings above it, and the items and the introduction of the list that it is in
    alone: bool = False  # a paragraph, a row or an item without a number that holds nothing else
    opens: bool = True  # the first sentence of its paragraph or item


class Repeat(NamedTuple):
    """Neighbouring passages that stand there a second time, and where the first of them stood before."""

    again: tuple[Passage, ...]
    first: Passage
    same: bool  # word for word


class Contradiction(NamedTuple):
    """Two passages that cannot both be followed. ``together`` is false when their headings name different things, so
    that each of them may hold in its own place."""

    later: Passage
    earlier: Passage
    together: bool


def words(text: str) -> tuple[str, ...]:
    return tuple(word.lower().replace("\u2019", "'") for word in WORD.findall(text))


def size(found: Iterable[str]) -> float:
    return sum(0.5 if re.match(f"[{WIDE}]", word) else 1.0 for word in found)


def plain(text: str) -> str:
    """The text without the marks of Markdown. What stands in backticks stays as it is."""
    parts = CODE.split(LINK.sub(r"\1", text))
    return "".join(part if at % 2 else MARKS.sub("", part) for at, part in enumerate(parts)).strip()


def passages(text: str, file: str = "SKILL.md", first: int = 1) -> list[Passage]:
    """The parts of a Markdown text in their order, with the line on which each of them begins."""
    found: list[Passage] = []
    headings: list[str] = []
    above: list[tuple[int, str]] = []  # the items of a list around a line, with their indentation
    block: list[tuple[int, str]] = []
    code: list[str] = []
    fence, opened, deep, numbered = "", 0, 0, False

    def add(text: str, line: int, kind: str, alone: bool = False, opens: bool = True) -> None:
        text = text if kind == "code" else plain(text)
        if spoken := words(text):
            under = (*headings[1:], *(item for indent, item in above if indent < deep))  # the first heading is the title
            found.append(Passage(" ".join(text.split()), spoken, line, file, kind, tuple(filter(None, under)), alone, opens))

    def close() -> None:
        whole, at, row = "\n".join(line for _, line in block), 0, 0
        ends = [*(match.end() for match in SENTENCE.finditer(whole)), len(whole)]
        for end in ends if block else ():
            add(whole[at:end], block[row][0], "text", len(ends) == 1 and not numbered, not at)
            at, row = end, row + whole.count("\n", at, end)
        if (label := plain(whole)).endswith(":") and (not above or above[-1][0] < deep):
            above.append((deep - 1, label))  # it introduces the list that follows
        block.clear()

    lines = text.split("\n")
    for number, line in enumerate(lines, first):
        marker = FENCE.match(line)
        if fence:
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                add("\n".join(code), opened, "code")
                fence = ""
            else:
                code.append(line)
            continue
        indent = len(line) - len(line.lstrip())
        if marker:
            close()
            fence, opened, code = marker[1], number + 1, []
        elif heading := HEADING.match(line):
            close()
            level = len(heading[1])
            headings[level - 1:] = [*[""] * (level - 1 - len(headings)), plain(heading[2].rstrip("#"))]
            above.clear()
        elif line.lstrip().startswith("|"):
            close()
            following = lines[number - first + 1] if number - first + 1 < len(lines) else ""
            if not RULER.match(line) and not ("-" in following and RULER.match(following)):  # a header says nothing by itself
                add(line.strip().strip("|"), number, "row", True)
        elif not line.strip():
            close()
        elif item := ITEM.match(line):
            close()
            deep, numbered = indent, item[0].lstrip()[0].isdigit()  # the steps of a list with numbers may come back
            above[:] = [(at, text) for at, text in above if at < indent]
            above.append((indent, plain(line[item.end():])))
            block.append((number, line[item.end():]))
        else:
            if not block:
                deep, numbered = indent, False
                above[:] = [(at, text) for at, text in above if at < indent]
            block.append((number, line.strip().removeprefix(">")))
    close()
    return found


# ------------------------------------------------------------------------------------------------ twice


def repeats(found: list[Passage], outside: int = 0) -> list[Repeat]:
    """What stands in the passages a second time. The first ``outside`` ones are only looked up, not searched."""
    places: dict[tuple[str, tuple[str, ...]], list[int]] = {}
    keys = [(passage.kind, passage.words) for passage in found]
    result, covered = list[Repeat](), set[int]()
    at = 0
    while at < len(found):
        best, start = 0, 0
        for earlier in places.get(keys[at], [])[-SEVERAL:]:
            length = 0
            while at + length < len(found) and earlier + length < at and keys[earlier + length] == keys[at + length] \
                    and found[earlier + length].file == found[earlier].file and found[at + length].file == found[at].file:
                length += 1
            if length > best:
                best, start = length, earlier
        total = sum(size(passage.words) for passage in found[at:at + best])
        beside = best and all(one.alone and two.alone and (one.under, one.text) == (two.under, two.text) for one, two in zip(found[at:at + best], found[start:start + best], strict=True))
        if best and total >= (SHORT if beside else LEAST) and at >= outside:
            result.append(Repeat(tuple(found[at:at + best]), found[start], True))
            covered |= {*range(at, at + best), *range(start, start + best)}
        for index in range(at, at + max(best, 1)):
            places.setdefault(keys[index], []).append(index)
        at += max(best, 1)
    for at, other in _alike(found):
        if at >= outside and at not in covered and not _telling(found[at], found[other]):
            covered.add(at)
            result.append(Repeat((found[at],), found[other], False))
    return sorted(result, key=lambda repeat: repeat.again[0].line)


def _alike(found: list[Passage]) -> Iterator[tuple[int, int]]:
    """Sentences with an earlier one that has almost the same words, the most similar first."""
    index: dict[tuple[str, str], list[int]] = {}
    for at, passage in enumerate(found):
        if passage.kind != "text" or size(passage.words) < LEAST:
            continue
        pairs = set(pairwise(passage.words))
        shared: dict[int, int] = {}
        for pair in pairs:
            for other in index.get(pair, [])[-SEVERAL:]:
                shared[other] = shared.get(other, 0) + 1
        for other, number in sorted(shared.items(), key=lambda item: -item[1]):
            theirs = found[other]
            if number / (len(pairs) + len(set(pairwise(theirs.words))) - number) < ALIKE:
                break
            yield at, other
        for pair in pairs:
            index.setdefault(pair, []).append(at)


def _telling(one: Passage, other: Passage) -> set[str]:
    """The words that make another instruction of a sentence: a number, a name of something, or a no in only one of them."""
    names = {word.lower() for passage in (one, other) for word in WORD.findall(passage.text)[1:] if word[0].isupper()}
    both = bool(NO & set(one.words)) and bool(NO & set(other.words))
    return {word for word in set(one.words) ^ set(other.words) if (word in NO and not both) or word in names or re.search(r"[\d_./:@$<{]", word)}


# ------------------------------------------------------------------------------------------------ against each other

NO = {"no", "not", "never", "avoid", "none", "without", "don't", "mustn't", "shouldn't", "cannot", "can't", "isn't", "only", "except", "unless"}
PARTLY = {"only", "except", "unless", "without"}  # they narrow a rule and do not turn it round
BANS = {"not", "never", "don't", "mustn't", "shouldn't"}
TURNS = BANS | {"always", "do", "please"}  # without them a demand and its ban are the same
QUOTED = re.compile(r"\"[^\"\n]{1,300}\"|\u201c[^\u201d\n]{1,300}\u201d|(?<!\w)'[^'\n]{2,300}'(?!\w)")
CALL = re.compile(r"(?<=[\w$])\([^()\n]{0,80}\)")  # the brackets of "run(x)" and "file(s)"
SPACE = r"(?:(?<!\s)\s+)?"  # before a sign: tried once for a row of blanks
ASIDE = re.compile(SPACE + r"\(([^()\n]{0,300})\)")
ARROW = re.compile(SPACE + r"(?:\u2192|\u21d2|\u279c|(?<![-=])[-=]+>)\s*")  # "Polish input -> Polish output" says for which case
BREAK = re.compile(r"[;()]\s*|\s[\u2014\u2013-]\s|[.!?](?:\s|$)|,?\s(?:but|however)\s|\u2014|,\s(?=not\s)|(?<=:)\s", re.I)
CONDITION = re.compile(r"\b(?:if|when|whenever|unless|except|until|till|while|before|after|without|once|only|instead|rather|other than|because|since|as|where|"
                       r"otherwise|by default|first|during|in case|for these|for this|for that|for those|for such)\b", re.I)
CASE = re.compile(r"(?:if|when|whenever|unless|except|for|in|on|at|with|without|during|after|before|while|once|until|where|under|only|by|optional|legacy|default)\b", re.I)
MANNER = re.compile(r"\b(?:alone|just|directly|yet|again|manually|automatically|by hand)\b", re.I)  # "do not run it directly" lets it run
LEADING = re.compile(r"^(?:if|when|whenever|unless|for|in|on|at|with|without|during|after|before|while|once|until|where|under|to|by|as)\b[^,]{0,200},\s*", re.I)
FORBID = re.compile(r"^(?P<who>[^,]{0,80}?)\s*\b(?:(?:must|should|shall|may)\s+(?:not|never)|mustn['\u2019]t|shouldn['\u2019]t)\s+(?P<what>.+)$"
                    r"|^(?:please\s+|you\s+)?(?:do\s+not|don['\u2019]t|never|avoid|refrain\s+from)\s+(?:ever\s+)?(?P<bare>.+)$", re.I)
DEMAND = re.compile(r"^(?P<who>[^,]{0,80}?)\s*\b(?:must|should|shall)\s+(?:always\s+)?(?P<what>(?!not\b|never\b).+)$"
                    r"|^(?:please\s+|you\s+|always\s+|make\s+sure\s+to\s+|be\s+sure\s+to\s+|remember\s+to\s+)*(?P<bare>.+)$", re.I)
BANNED = re.compile(r"(?:(?:things? )?(?:you |agents? )?(?:must |should )?(?:do not|don['\u2019]?ts?|not|never)(?: ever| do(?: this| these| any of (?:this|these|the following))?)?|forbidden|prohibited|not allowed)\W*$", re.I)
UNFINISHED = re.compile(r"\b(?:that|which|who|because|when|if|where|whether|by|includ(?:e|es|ing)|are|is)\s*:$", re.I)  # "operators that fail are the ones that:"
NUMBER = r"\d+(?:[.,]\d+)*"
LIMIT = re.compile(rf"\b(?P<most>at\s+most|max(?:imum)?(?:\s+of)?|up\s+to|no\s+more\s+than|not\s+more\s+than|under|below|less\s+than|fewer\s+than|within"
                   rf"|limit(?:ed)?\s+to)\s+(?P<high>{NUMBER})\s*(?P<unit>%|[a-z]+)?"
                   rf"|\b(?P<least>at\s+least|min(?:imum)?(?:\s+of)?|no\s+(?:less|fewer)\s+than)\s+(?P<low>{NUMBER})\s*(?P<of>%|[a-z]+)?"
                   rf"|(?<![\d.,/:-])(?P<range>\d{{1,6}}\s?(?:-|\u2013|to)\s?\d{{1,6}})\s+(?P<each>%|[a-z]+)", re.I)
EXAMPLES = re.compile(r"\b(?:bad|good|wrong|incorrect|correct|don['\u2019]?ts?|do not|avoid|anti-?patterns?|mistakes?|pitfalls?|never|not|examples?|(?:before|after)(?=\s*(?:[:|(]|$))|problems?|"
                      r"errors?|limitations?|red flags?|rationali[sz]ations?|myths?|excuses?|options?|alternatives?|choices|features?|capabilit(?:y|ies)|supported|use cases?|"
                      r"scenarios?)\b|[\u2717\u2718\u274c\u2705\u2713\u2714\U0001f6ab]", re.I)
BAD = re.compile(r"\b(?:bad|wrong|incorrect|don['\u2019]?ts?|do not|avoid|anti-?patterns?|mistakes?|pitfalls?|never|not|red flags?|rationali[sz]ations?|myths?|excuses?)\b"
                 r"|[\u2717\u2718\u274c\U0001f6ab]", re.I)
STRICT = re.compile(r"(?:please\s+|you\s+)?always\b|(?:make|be)\s+sure\s+to\b|remember\s+to\b|[^,]{0,80}?\b(?:must|should|shall)\b", re.I)  # asked for under any heading
VERBS = frozenset(words("""accept add allow answer append apply approve ask assume attach block branch break build cache call change check choose clear click close collect combine
comment commit compare compile compute confirm convert copy count create decline define delete deploy describe disable display document download drop edit embed
emit enable end enter escape estimate exceed execute expand explain export expose fabricate fetch fill filter finish fix follow force format generate give group
guess handle hardcode hide ignore import include infer insert install invent invoke keep launch leave limit link list load lock log mention merge mix modify move
name nest notify omit open output overwrite parse pass paste pick place poll prefer print proceed provide publish pull push put quote raise read rebase record
reference reject release rely remove rename repeat replace reply report request require reset respond restart retry return reuse revert review rewrite round run
save say schedule select send set share show sign skip sort split start state stop store strip submit suggest summarize suppress swallow switch test translate trim
truncate trust try turn update upgrade upload use validate verify wait warn wrap write"""))  # asked for in the middle of a sentence
DIGITS = {word: str(number) for number, word in enumerate(words("two three four five six seven eight nine ten eleven twelve"), 2)}
LITTLE = frozenset(words("""a an the this that these those it its they them their your you we our us i my is are be been being was were will would can could may might
of to in on at for from by with into onto per via and or also very really any all each every some ever always must should shall please make sure keep stay ensure
have has had does using e.g i.e etc agent agents claude model assistant such than as so if when there here about"""))


class Rule(NamedTuple):
    asks: bool
    verb: str
    about: frozenset[str]
    condition: frozenset[str]
    text: str
    whole: bool  # not only an item of an enumeration
    told: bool  # it begins with a verb that is known, or says who must do it; "brief description" does not


class Bound(NamedTuple):
    kind: str
    number: str
    unit: str
    about: frozenset[str]
    condition: frozenset[str]

    def excludes(self, other: Bound) -> bool:
        """Whether nothing keeps to both, or both set the same limit in two ways."""
        if self.kind == other.kind:
            return self.number != other.number
        most, least = (self, other) if self.kind == "most" else (other, self)
        return (most.kind, least.kind) == ("most", "least") and float(most.number.replace(",", ".")) < float(least.number.replace(",", "."))


def stem(word: str) -> str:
    """A word without its usual endings, so that "commit", "commits" and "committing" are one."""
    word = word.removesuffix("'s")
    if not word.isalpha():
        return word
    for ending in ("ing", "ied", "ies", "ed", "es", "s"):
        if word.endswith(ending) and len(word) - len(ending) >= 2 and not word.endswith("ss"):
            word = word.removesuffix(ending) + ("y" if ending in ("ied", "ies") else "")
            break
    return word[:-1] if len(word) > 3 and word[-1] == word[-2] else word.removesuffix("e")


def content(text: str) -> frozenset[str]:
    """The words that say what a text is about."""
    found = ((word.lower().replace("’", "'"), re.search("[a-z][A-Z]", word)) for word in WORD.findall(text))
    return frozenset(DIGITS.get(word) or (word if name else stem(word)) for word, name in found if word not in LITTLE)  # "getItems" is not "getItem"


# Words of headings and labels that do not say when a rule holds.
USUAL = content("""rule checklist workflow guideline overview step output format formatting quick reference summary note gotcha tip best practice important requirement
constraint instruction general critical key principle core section style basics guide final remember usage convention quality warning hint rules process procedure
standard standards policy policies must always how what why do don't not things details detail content writing review reviewing self check checks verify before after""")


# Words that exclude each other: a text is in one language, a file in one format. Words with a slash between them say the same.
KINDS = ("""english polish german french spanish italian portuguese dutch japanese chinese korean russian ukrainian czech slovak swedish norwegian danish finnish turkish arabic
            hebrew hindi greek hungarian romanian bulgarian vietnamese indonesian thai""",
         "json yaml xml markdown html csv toml plaintext", "tabs spaces", "single double", "lowercase uppercase titlecase camelcase pascalcase snakecase kebabcase",
         "brief/short/concise/terse long/lengthy/detailed/verbose", "keep/preserve delete/remove", "include exclude/omit", "show/display hide", "enable disable", "allow forbid/deny/block")
ONE_OF = tuple({stem(word): group.split("/")[0] for group in kind.split() for word in group.split("/")} for kind in KINDS)
TWO_WORDS = re.compile(r"\b(plain|upper|lower|title|camel|pascal|snake|kebab)[ _-](text|case)\b", re.I)
DEEDS = 6  # from here on they are verbs
POINTING = frozenset(("it", "this", "that", "them", "these", "those", "one", "any", "so", "such", "either", "both", "all"))
_LISTED = "|".join(re.split(r"[\s/]+", " ".join(KINDS[:5])))
ONLY = re.compile(rf"\bonly\s+(?=(?:[\w'-]+\s+){{0,4}}(?:{_LISTED})\b)|\bas\s+(?=(?:an?\s+)?(?:{_LISTED})\b)", re.I)  # "only in English" and "as JSON" are no conditions
PREFERENCE = re.compile(r"^(?:prefer|choose|favou?r|use|pick)\s+(?P<one>\S(?:.*?\S)??)\s+(?:over|to)\s+(?P<other>.+)$", re.I)
UNITS = content("""second minute hour day week word character line sentence paragraph page time retry attempt try item bullet point token percent example question column
row space file""")
NAMING = content("""branch file folder directory function method command tool skill api library package class module option flag field itself own explicitly simply actually
really""")  # words that only say what kind of thing is meant
MUCH = LITTLE | frozenset(words("""under below above over within most least than maximum minimum max min only exactly around roughly nearly almost first last next
another after before between until then not no"""))  # a number behind these says how much
COUNTED = content(" ".join(VERBS)) | content("indent sleep reply pause communicate speak draft compose")
CHOSEN = content("use prefer choose pick")
EQUAL = dict.fromkeys(content("reply respond"), stem("answer"))


def _clauses(passage: Passage) -> Iterator[tuple[str, frozenset[str]]]:
    """The parts of a passage that can be a rule, each with the words that say when it holds."""
    cells, case = (passage.text.split("|") if passage.kind == "row" else [passage.text]), frozenset[str]()
    for cell in cells:
        text = TWO_WORDS.sub(r"\1\2", QUOTED.sub(" ", CALL.sub("", cell)))
        asides = ASIDE.findall(text)
        cases = case | content(" ".join(aside for aside in asides if CASE.match(aside)))
        for sentence in (ASIDE.sub("", text), *asides):
            condition = cases
            found: list[tuple[str, frozenset[str]]] = []
            for part in BREAK.split(ONLY.sub("", sentence)):
                part = (part or "").strip(" \t,.!?;`-")
                if part.endswith(":"):  # a label, or the beginning of a list
                    condition |= content(part) - USUAL
                    continue
                *before, part = ARROW.split(part)
                given = " ".join(before)
                if not given and (leading := LEADING.match(part)):
                    given, part = leading[0], part[leading.end():]
                if given:
                    condition |= content(given) | {"?"}
                own = condition
                if later := CONDITION.search(part):
                    own |= content(part[later.start():]) | {later[0].lower()}
                    part = part[:later.start()]
                if 0 < len(part := part.strip()) <= LONGEST:
                    found.append((part, own | {word.lower() for word in MANNER.findall(part)}))
                elif found and later:  # "never push - unless the user asks for it"
                    found[-1] = (found[-1][0], found[-1][1] | own)
            yield from found
        case |= content(cell)  # the other cells of a row say what it is about


def _no_rule(passage: Passage) -> bool:
    """Code, and the items of a list that end the sentence above it: "requests that fail are the ones that:"."""
    return passage.kind == "code" or any(map(UNFINISHED.search, passage.under))


def _told_as(signs: re.Pattern[str], passage: Passage) -> bool:
    """Whether the headings above a passage, or its own first words, say that it is an example, or how not to do it."""
    label = signs.search(passage.text)
    return (label is not None and label.end() <= 12) or any(map(signs.search, passage.under))


@lru_cache(5000)
def rules(passage: Passage) -> tuple[Rule, ...]:
    """What a passage asks for and what it forbids."""
    found: list[Rule] = []
    if _no_rule(passage):
        return ()
    shown, bad = _told_as(EXAMPLES, passage), _told_as(BAD, passage)
    banned = passage.opens and passage.under and BANNED.match(passage.under[-1])  # an item of a list that begins with "Don't:"
    for number, (part, condition) in enumerate(_clauses(passage)):
        forbids = FORBID.match(part) or (FORBID.match(f"never {part}") if banned and not number else None)
        match = forbids or (None if (bad if STRICT.match(part) else shown) else DEMAND.match(part))  # "Use tabs" under the heading "Example" is no demand
        if not match or part.startswith("["):  # "[list] the names of the files" tells a type
            continue
        who, sentence = content(match["who"] or ""), match["bare"] or match["what"]
        further = re.finditer(r",?\s+(?:or|and|nor)\s+|,\s+" if forbids else r",?\s+(?:and|then|and then)\s+|,\s+", sentence)
        for text in (sentence, *(sentence[end.end():] for end in further)):  # "do not push or open a pull request"
            whole = text is sentence
            if who and text.lower().startswith("be "):
                text = text[3:]  # "type hints must be added"
            spoken = words(text)
            if not spoken or (spoken[0] not in VERBS and (not whole or len(spoken) + len(who) < 2)):
                continue
            if POINTING & set(spoken[1:]) and len(content(text)) < 2:
                continue  # "do not use it" is about what stands before
            if not forbids and len(spoken) > 1 and part != passage.text.rstrip(".!") and all(re.match(r"[A-Z](?![A-Z])", word) for word in WORD.findall(text)):
                continue  # "Allow Policies" in the middle of a sentence is a name
            if re.search(r"[^suia]s$", spoken[0]) or (spoken[0].endswith("ing") and not part.lower().startswith("avoid")):
                continue  # "never modifies events" and "compiling programs" tell what something does
            told = bool(who) or spoken[0] in VERBS or spoken[0] == "be" or stem(spoken[0]) in COUNTED
            found.append(Rule(not forbids, stem(spoken[0]), content(text) | {stem(spoken[0])} | who, condition, text, whole, told))
    return tuple(found)


def _decided(rule: Rule) -> Iterator[tuple[tuple[object, ...], frozenset[str]]]:
    """What a demand decides, and for what: how to indent, with 2 spaces; what to use for the tests, pytest."""
    about = frozenset(EQUAL.get(word, word) for word in rule.about)
    for number, kind in enumerate(ONE_OF):
        named = about.intersection(kind) if number < DEEDS else {rule.verb}.intersection(kind)
        if len(chosen := frozenset(kind[word] for word in named)) == 1 and about - named:
            yield (number, about - named), chosen
    numbers = frozenset(word for word in about if re.fullmatch(r"\d+(?:[.,]\d+)?", word))
    if len(numbers) == 1 and about & UNITS and rule.verb in COUNTED:
        yield ("number", about - numbers), numbers
    if match := PREFERENCE.match(rule.text):
        one, other = content(match["one"]), content(match["other"])
        yield ("over", one | other), one
    tool, _, purpose = rule.text.partition(" for ")
    if rule.verb in CHOSEN and (chosen := content(tool) - CHOSEN) and (meant := content(purpose)):
        yield ("for", meant), chosen


@lru_cache(5000)
def bounds(passage: Passage) -> tuple[Bound, ...]:
    """The numbers that a passage sets as limits."""
    found: list[Bound] = []
    for part, condition in _clauses(passage) if passage.kind != "code" else ():
        limits = list(LIMIT.finditer(part))
        if len(limits) != 1:
            continue  # several things in one sentence
        limit = limits[0]
        kind = "most" if limit["most"] else "least" if limit["least"] else "range"
        number = re.sub(r"\s|,(?=\d{3})", "", limit["high"] or limit["low"] or limit["range"]).replace("\u2013", "-").replace("to", "-")
        found.append(Bound(kind, number, stem((limit["unit"] or limit["of"] or limit["each"] or "").lower()),
                           content(part[:limit.start()] + " " + part[limit.end():]), condition))
    return tuple(found)


def _names(passage: Passage) -> set[str]:
    """The numbers that are the name of something, as in "page 2" and "step 2". In "2 spaces" and "a length of 100" they say how much."""
    spoken, found = ["", "", *passage.words, ""], set()
    for first, before, word, after in zip(spoken, spoken[1:], spoken[2:], spoken[3:], strict=False):
        asks = before in VERBS and first not in VERBS  # "retry 3 times", but not "check test 3"
        counts = asks or before in MUCH or (after.endswith("s") and stem(after) in UNITS)
        if word.isdigit() and before and not counts:
            found.add(word)
    return found


def _apart(one: Passage, other: Passage, about: frozenset[str]) -> bool:
    """Whether the headings and lists that the two stand in name something else: then both can be right."""
    return bool((content(" ".join(one.under)) ^ content(" ".join(other.under))) - USUAL - about)


def contradictions(found: list[Passage], outside: int = 0) -> list[Contradiction]:
    """Pairs of passages that ask for the opposite, or decide the same thing differently. The later one of a pair is not
    among the first ``outside`` passages."""
    pairs: dict[tuple[int, int], Contradiction] = {}
    table: list[int] = []  # for each passage the place of the first row of its table, or -1
    for at, passage in enumerate(found):
        goes_on = at and passage.file == found[at - 1].file and passage.line - found[at - 1].line < 4
        table.append(-1 if passage.kind != "row" else table[-1] if goes_on and table[-1] >= 0 else at)

    def add(one: int, other: int, about: frozenset[str], elsewhere: bool = False) -> None:
        later, earlier = max(one, other), min(one, other)
        if table[later] == table[earlier] >= 0:
            return  # the rows of a table stand for different cases
        mine, theirs = _names(found[later]), _names(found[earlier])
        if mine and theirs and mine != theirs:
            return  # what holds for page 2 says nothing about page 1
        together = not _apart(found[later], found[earlier], about)
        if later != earlier and (together or elsewhere):
            pairs.setdefault((later, earlier), Contradiction(found[later], found[earlier], together))

    asked: dict[str, list[tuple[int, Rule]]] = {}
    forbidden: list[tuple[int, Rule]] = []
    decided: dict[tuple[object, ...], list[tuple[int, frozenset[str], Rule]]] = {}
    for at, passage in enumerate(found):
        for rule in rules(passage):
            if not rule.asks:
                forbidden.append((at, rule))
                continue
            asked.setdefault(rule.verb, []).append((at, rule))
            for what, chosen in _decided(rule) if rule.told else ():
                known = decided.setdefault((*what, rule.condition), [])
                for before, theirs, other in known[-SEVERAL:]:
                    if not chosen & theirs:
                        add(at, before, rule.about | other.about, True)
                known.append((at, chosen, rule))
    both = ((no, yes) for no in forbidden for yes in asked.get(no[1].verb, []))
    for (at, ban), (before, demand) in islice(both, PAIRS):
        common, about = len(ban.about & demand.about), ban.about | demand.about
        enough = 1 if len(ban.condition) > 2 else 2  # "confirm before you delete anything" speaks of one thing, and says when
        if ban.condition == demand.condition and common >= enough and common / len(about) >= (ALIKE if common > 2 else 1) and not ban.about - demand.about - NAMING:
            add(at, before, about, True)  # a ban with a further word, "the raw message", leaves room for the demand
        elif ban.whole and not ban.condition and ban.about <= demand.about and found[at].alone and found[before].alone:
            add(at, before, about)  # "never push to main" leaves no room for "push to main after the tests"
    limits: dict[str, list[tuple[int, Bound]]] = {}
    for at, passage in enumerate(found):
        for bound in bounds(passage):
            set_before = limits.setdefault(bound.unit, [])
            for before, limit in set_before[-SEVERAL:]:
                common, about = len(bound.about & limit.about), bound.about | limit.about
                if common and common / len(about) >= ALIKE and bound.excludes(limit) and bound.condition == limit.condition:
                    add(at, before, about)  # under another heading another limit is no surprise
            set_before.append((at, bound))
    for at, before in _alike(found):
        telling = _telling(found[at], found[before])
        asks = all(any(rule.told for rule in rules(passage)) or bounds(passage) for passage in (found[at], found[before]))
        numbers = {word for word in telling if re.fullmatch(r"[\d.,]+", word)}
        one_more = numbers.isdisjoint(found[at].words) or numbers.isdisjoint(found[before].words)  # "Step 2: ..." is no other number
        if telling and asks and telling <= numbers | (NO - PARTLY) and not (numbers and one_more):
            add(at, before, content(f"{found[at].text} {found[before].text}"))
    same: dict[tuple[str, ...], list[tuple[int, bool]]] = {}  # the words of each passage without a no and without the numbers
    for at, passage in enumerate(found):
        bare = tuple("#" if re.fullmatch(r"\d[\d.,]*", word) else word for word in passage.words if word not in TURNS)
        if len(bare) < 2 or _no_rule(passage) or passage.text.endswith(":"):
            continue
        a_ban = bool(FORBID.match(passage.text)) and sum(word in BANS for word in passage.words) % 2 == 1
        stood = same.setdefault(bare, [])
        for before, banned in stood[-SEVERAL:]:
            numbers = {word for word in passage.words if word[0].isdigit()} ^ {word for word in found[before].words if word[0].isdigit()}
            if a_ban == banned and numbers and bounds(passage) and bounds(found[before]):
                add(at, before, content(passage.text))
            elif a_ban != banned and not numbers and not _told_as(BAD, passage if banned else found[before]):
                add(at, before, content(passage.text), True)
        stood.append((at, a_ban))
    return [pairs[key] for key in sorted(pairs) if key[0] >= outside]
