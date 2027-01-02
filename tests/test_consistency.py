"""Rules that contradict each other, and what a skill says twice."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from brillq_playbook import consistency, validate, validate_skill
from brillq_playbook.validate import MAX_TEXTS, MAX_TOLD
from brillq_playbook.visual import draw

DESCRIPTION = "Checks invoices against purchase orders. Use when invoices arrive for approval."

AGAINST = [
    ("Always use tabs.", "Never use tabs."), ("Use tabs for indentation.", "Use spaces for indentation."), ("Use tabs.", "Use spaces."),
    ("Always answer in English.", "Always answer in Polish."), ("Answer only in English.", "Reply in Polish."), ("Respond in English.", "Do not respond in English."),
    ("Always run the tests before committing.", "Never run the tests before committing."), ("Ask the user before deleting files.", "Do not ask the user before deleting files."),
    ("Commit after every change.", "Never commit."), ("Keep answers under 100 words.", "Keep answers under 300 words."),
    ("Write at most 3 sentences.", "Write at least 5 sentences."), ("Retry 3 times.", "Retry five times."), ("Indent with 2 spaces.", "Indent with 4 spaces."),
    ("Return JSON.", "Return Markdown."), ("Return the result as JSON.", "Return the result as plain text."),
    ("Use pytest for unit tests.", "Use unittest for unit tests."), ("Use single quotes.", "Use double quotes."),
    ("Write file names in lowercase.", "Write file names in upper case."), ("You must include the source.", "You must not include the source."),
    ("Include the full stack trace in the report.", "Do not include the full stack trace in the report."), ("Push directly to main.", "Never push directly to main."),
    ("Never use emojis.", "Use emojis in the headings."), ("Use at most 5 tools.", "Use at most 10 tools."), ("Always cite sources.", "Avoid citing sources."),
    ("Explain your reasoning.", "Don't explain your reasoning."), ("Show the plan to the user.", "Never show the plan to the user."),
    ("Use the cache.", "Do not use the cache."), ("Do not modify existing tests.", "Modify existing tests when needed."),
    ("Limit the summary to 200 words.", "Limit the summary to 500 words."), ("Be brief.", "Be detailed."),
    ("Create a new branch for each fix.", "Do not create branches."), ("Summaries should be at least 300 words.", "Summaries should be at most 100 words."),
    ("Always add type hints.", "Type hints should not be added."), ("Prefer composition over inheritance.", "Prefer inheritance over composition."),
    ("Delete temporary files.", "Keep temporary files."), ("Leave 2 blank lines between functions.", "Leave 1 blank line between functions."),
    ("Set the line length to 100.", "Set the line length to 120."), ("Retry each request 3 times.", "Retry each request 5 times."), ("Read page 2.", "Never read page 2."),
    ("Keep every item of the list that you send to the customer under 20 words.", "Keep every item of the list that you send to the customer under 40 words."),
    ("Ask the user for 3 examples of the text that the page shows.", "Ask the user for 5 examples of the text that the page shows."),
    ("Check that the list of the tool does carry the name of its author.", "Check that the list of the tool does not carry the name of its author.")]
TOGETHER = [
    ("Use tabs for indentation.", "Use spaces for alignment."), ("Answer in English.", "Answer in JSON."), ("Never push to main.", "Push to a feature branch."),
    ("Use pytest for unit tests.", "Use Playwright for browser tests."), ("Retry 3 times.", "Wait 5 seconds."),
    ("Write at least 3 sentences.", "Write at most 5 sentences."), ("Never commit without tests.", "Commit after the tests pass."),
    ("Do not use emojis in code.", "Use emojis in headings."), ("Keep the title under 60 characters.", "Keep the body under 300 characters."),
    ("Use JSON for the config.", "Use YAML for the workflow."), ("If the user writes Polish, answer in Polish.", "If the user writes English, answer in English."),
    ("Do not ask for the name.", "Ask for the address."), ("Use the cache in CI.", "Do not use the cache in local runs."),
    ("Never print secrets.", "Print the summary."), ("Use double quotes for strings.", "Use single quotes for characters."),
    ("Avoid long functions.", "Use short functions."), ("Don't guess.", "Ask when unsure."), ("Use at most 5 tools.", "Use at least 2 examples."),
    ("Save the report as PDF.", "Save the data as CSV."), ("Read `a.md` for tables.", "Read `b.md` for charts."),
    *((text.format(1, 20), text.format(2, 40)) for text in (  # the number of a page is its name
        "Check page {0} of the form and write down the fields that are empty.", "Check line {0} of the config.", "Run step {0} of the checklist before you commit.",
        "Translate question {0} word by word.", "Show table {0} row by row.", "Keep page {0} under {1} words.", "For slide {0} use at most {1} words.",
        "Review comment {0} and answer it in one sentence.", "Keep the summary of chapter {0} under {1} words in the final report."))]
LONG = "Compare the amount of every line of the invoice with the order before you send the report to the customer."


def make(root: Path, body: str, name: str = "demo-skill", description: str = DESCRIPTION, **files: str) -> Path:
    folder = root / name
    (folder / "references").mkdir(parents=True)
    (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {description}\n---\n\n{body}\n", encoding="utf-8")
    for file, text in files.items():
        (folder / "references" / f"{file}.md").write_text(text, encoding="utf-8")
    return folder


def said(folder: Path, *codes: str) -> list[tuple[str, str, int | None, str]]:
    return [(issue.level, issue.file, issue.line, issue.message) for issue in validate_skill(folder).issues if issue.code in codes]


@pytest.mark.parametrize("one,other", AGAINST)
def test_rules_against_each_other(tmp_path, one, other):
    first = said(make(tmp_path / "1", f"# Rules\n\n- {one}\n- {other}"), "contradiction")
    assert first == [("warning", "SKILL.md", 9, f'contradicts line 8, "{one}": "{other}"')]
    assert len(said(make(tmp_path / "2", f"# Rules\n\n- {other}\n- Be polite.\n- {one}"), "contradiction")) == 1


@pytest.mark.parametrize("one,other", TOGETHER)
def test_rules_that_hold_together(tmp_path, one, other):
    assert said(make(tmp_path / "1", f"# Rules\n\n- {one}\n- {other}"), "contradiction") == []
    assert said(make(tmp_path / "2", f"# Rules\n\n- {other}\n- {one}"), "contradiction") == []


@pytest.mark.parametrize("body", [
    "**DO:**\n\n- Use spaces\n\n**DON'T:**\n\n- Use tabs\n\nNever use tabs.",  # the line in bold says what the list below it is
    "## Never\n\n- Push to main; push to a branch\n\n## Steps\n\n1. Push to a branch",
    "| Part | Rule |\n|---|---|\n| Titles | Use at most 5 words. |\n| Texts | Use at most 50 words. |",  # the rows of a table stand for different cases
    "Ask one question at a time.\n\nNever ask more than one question at a time.",
    "| Rule | Language |\n|---|---|\n| Use spaces. | Python |\n| Use tabs. | Go |",
    "Open the page of the account: Allow Policies\n\nNever allow policies.",  # a name on that page
    "Polish input \u2192 answer in Polish.\n\nEnglish input \u2192 answer in English.",
    "The old script is kept for comparison; do not use it.\n\nFor every report open the template and use it.",
    "Never call `getItem()` in a loop.\n\nCall `getItems()` in a loop.",
    "Never delete a file (except when the user asks for it).\n\nDelete the file.",
    "Never delete a file \u2013 unless the user asks for it.\n\nDelete the file.",
    "Never send the raw message.\n\nSend the message.",
    "Requests that fail are the ones that:\n\n- Ask for the address\n\nNever ask for the address.",  # the list ends the sentence above it
    "- Summary: brief description\n- Body: detailed description", "- Too long\n- Too short",
    "1 modules: [list] the part of the weights that the setting is meant for.\n\n8 modules: [list] the part of the weights that the setting is meant for.",
    "Use this skill when the user asks for a plan of the whole journey.\n\nUse this skill ONLY when the user asks for a plan of the whole journey.",
    "Use when:\n\n- A test fails\n\nDon't use when:\n\n- All tests pass",  # what follows is the rule
    "Don't overwhelm the reader.\n\n\u274c Overwhelm the reader.", "## Bad\n\n- Every form must have a prefix\n\n## Good\n\n- Every form must not have a prefix",
    "The caller must keep the order of the groups and of the ranks that it sends to all of the others.\n\n"
    "Pattern 6: The caller must keep the order of the groups and of the ranks that it sends to all of the others.",  # one more number is no other number
    "## Titles\n\nKeep it under 60 characters.\n\n## Texts\n\nKeep it under 160 characters."])
def test_what_only_looks_like_a_contradiction(tmp_path, body):
    assert said(make(tmp_path, body), "contradiction") == []


@pytest.mark.parametrize("body,lines", [
    ("**DO:**\n\n- Use tabs\n\n**DON'T:**\n\n- Use tabs", (8, 12)), ("## Do\n\n- Ask the user first\n\n## Don't\n\n- Ask the user first", (8, 12)),
    ("## Never\n\n- Push to main\n- Invent numbers\n\n## Steps\n\n1. Push to main", (8, 13)), ("## Don't\n\n- Never commit keys\n\n## Do\n\n- Commit keys", (8, 12))])
def test_lists_of_what_to_do_and_what_not(tmp_path, body, lines):
    told = said(make(tmp_path, body), "contradiction")
    assert [(line, f"line {lines[0]}," in message) for _, _, line, message in told] == [(lines[1], True)]


def test_rules_for_different_cases(tmp_path):
    body = "## Reports\n\nAnswer in at most 300 words.\n\n## Messages\n\nAnswer in at most 50 words."
    assert said(make(tmp_path, body), "contradiction") == [
        ("info", "SKILL.md", 12, 'another rule than line 8, "Answer in at most 300 words.": "Answer in at most 50 words."; say when each of them holds')]


@pytest.mark.parametrize("one,other", [
    ("Don't overwhelm the reader.", "Overwhelm the reader."), ("Always impose one format on every file.", "Never impose one format on every file."),
    ("- Ask: a question must be answered first.", "- Ask: a question must not be answered first.")])
def test_the_same_sentence_with_and_without_a_no(tmp_path, one, other):
    for number, (first, second) in enumerate(((one, other), (other, one))):
        told = said(make(tmp_path / str(number), f"## Steps\n\n{first}\n\n## Replies\n\n{second}"), "contradiction")
        assert [(level, line) for level, _, line, _ in told] == [("info", 12)] and told[0][3].startswith("another rule than line 8")
    assert said(make(tmp_path / "together", f"## Steps\n\n{one}\n\n{other}"), "contradiction")[0][0] == "warning"


def test_another_limit_in_the_same_words(tmp_path):
    assert said(make(tmp_path, "## Videos\n\nKeep it under 30 seconds.\n\nKeep it under 60 seconds."), "contradiction") == [
        ("warning", "SKILL.md", 10, 'contradicts line 8, "Keep it under 30 seconds.": "Keep it under 60 seconds."')]


def test_what_must_be_done_under_any_heading(tmp_path):
    body = "## Features\n\n- You must name the source.\n- Names the source\n\n## Output\n\n- The source must not be named."
    assert [(level, line) for level, _, line, _ in said(make(tmp_path, body), "contradiction")] == [("info", 13)]


def test_examples_and_quotations_are_no_rules(tmp_path):
    for number, body in enumerate(("Never use tabs.\n\n```\nUse tabs.\n```", "- Never use tabs.\n- Bad: \"Use tabs.\"")):
        assert said(make(tmp_path / str(number), body), "contradiction") == [], body


def test_a_reference_file_against_the_skill(tmp_path):
    folder = make(tmp_path, "Never use tabs. Read `references/style.md`.", style="# Style\n\n- Use tabs.\n- Always cite sources.\n\nAvoid citing sources.\n")
    assert said(folder, "contradiction") == [
        ("warning", "references/style.md", 3, 'contradicts line 6 of SKILL.md, "Never use tabs.": "Use tabs."'),
        ("warning", "references/style.md", 6, 'contradicts line 4, "Always cite sources.": "Avoid citing sources."')]
    picture = draw([validate_skill(folder)]).svg()
    assert "style.md says otherwise" in picture and "style.md contradicts line 4" in picture


def test_the_body_against_the_description(tmp_path):
    folder = make(tmp_path, "Use tabs for indentation.", description="Formats code. Use spaces for indentation. Use when code needs formatting in a project.")
    assert said(folder, "contradiction") == [("warning", "SKILL.md", 6, 'contradicts the description, "Use spaces for indentation.": "Use tabs for indentation."')]
    assert "contradicts the description" in draw([validate_skill(folder)]).svg()


def test_what_stands_there_twice(tmp_path):
    folder = make(tmp_path, f"## Start\n\n{LONG}\n\n## End\n\n{LONG}\n\n{LONG.replace('customer', 'client')}")
    notes = said(folder, "repeated-text")
    assert [(level, line, message.split(":")[0]) for level, _, line, message in notes] == [("info", 12, "the same as line 8"), ("info", 14, "almost the same as line 8")]
    many = "\n\n".join(f"Step {name}: compare the {name} amount of every line of the invoice with the {name} order before the report goes out." for name in
                       ("net", "gross", "tax", "freight", "discount", "deposit", "rounding", "penalty"))
    assert said(make(tmp_path, f"## Start\n\n{many}\n\n## End\n\n{many}", "twice"), "repeated-text")[-1][0] == "warning"
    assert said(make(tmp_path, "Be polite.\n\nBe polite.", "short"), "repeated-text") == []
    pair = "## Names\n\n- `My Plugin` \u2192 `my-plugin`\n- `My--Plugin` \u2192 `my-plugin`"  # the same words in other characters
    assert said(make(tmp_path, pair, "names"), "repeated-text") == []


def test_what_a_reference_file_repeats(tmp_path):
    folder = make(tmp_path, f"{LONG}\n\nRead [more](references/more.md).", more=f"# More\n\n{LONG}\n")
    assert said(folder, "repeated-text") == [("info", "references/more.md", 3, f'the same as line 6 of SKILL.md: "{LONG[:77].rstrip()}..."')]


def test_two_skills_with_one_description(tmp_path):
    for name in ("one", "two"):
        make(tmp_path, "Do it.", name)
    make(tmp_path, "Do it.", "three", DESCRIPTION.replace("invoices", "receipts"))
    clashes = {report.name: [issue.message.split(";")[0] for issue in report.issues if issue.code == "description-clash"] for report in validate([tmp_path])}
    assert clashes == {"one": ["two has the same description"], "two": ["one has the same description"], "three": []}


def test_long_lists_are_cut(tmp_path):
    rules = "\n".join(f"- Use {number} spaces in {name} files." for name in (f"part{n}" for n in range(MAX_TOLD + 5)) for number in (2, 4))
    told = [issue for issue in validate_skill(make(tmp_path, rules)).issues if issue.code in ("contradiction", "repeated-text")]
    assert len(told) == MAX_TOLD + 1 and told[-1].message.startswith("5 more")


def test_texts_made_to_be_slow(tmp_path):
    began = time.process_time()
    words = " ".join(f"word{n % 50}" for n in range(12))
    for number, body in enumerate(("Never use tabs. Use tabs. " * 3_000, "".join(f"- Use {n} spaces.\n" for n in range(6_000)), f"{words}.\n\n" * 2_000,
                                   "".join(f"{words} {n}.\n\n" for n in range(2_000)), "a." * 50_000, "`" * 50_001, "never " * 20_000)):
        validate_skill(make(tmp_path / str(number), body))
    files = {f"r{n}": "Use tabs.\n" for n in range(MAX_TEXTS + 20)}
    validate_skill(make(tmp_path / "files", "Never use tabs.\n\n" + " ".join(f"`references/{name}.md`" for name in files), **files))
    assert time.process_time() - began < 60  # minutes when the time grows with the square of the length


def test_passages_keep_their_place():
    text = "# Title\n\nFirst sentence here. Second sentence here.\n\n1. One item\n   that goes on.\n\n| a | b |\n|---|---|\n| cell one | cell two |\n\n```sh\nrun it\n```\n"
    assert [(passage.kind, passage.line, passage.text) for passage in consistency.passages(text)][:3] == [
        ("text", 3, "First sentence here."), ("text", 3, "Second sentence here."), ("text", 5, "One item that goes on.")]
