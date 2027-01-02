# Measured on other people's data

The skills, the rules and the other validators come from the projects named below. brillQ ran the measurement. `run.py` repeats it.

## What was asked

An Agent Skill is a folder with a `SKILL.md`. A public specification says what has to be in it. Does `brillq-playbook validate` find the skills that break the specification, and leave the others alone? How do four other validators do on the same skills? `validate` also reports what no rule forbids, such as links that lead nowhere or two instructions that contradict each other. Are these reports true, and what do they miss?

Whether an agent works better with the ten skills of this package is another question. [agents.md](agents.md) has the answer for three open models.

## Whose data and tools

| Source | What it is | Version | Licence |
|---|---|---|---|
| [Agent Skills](https://github.com/agentskills/agentskills) | the specification, `docs/specification.mdx`, and the guides of the same project | commit `83021e2` | CC BY 4.0 |
| [awesome-agent-skills](https://github.com/libukai/awesome-agent-skills) | a public list; its tables "Official Skills" and "Featured Skills" name the collections | commit `3159af9` | Apache 2.0 |
| 42 official collections | 1,993 skills of Anthropic, AWS, Google, Microsoft, NVIDIA, OpenAI and others | commits in `public.py` | in `public.py` |
| 20 collections of the community | 519 skills | commits in `public.py` | in `public.py` |
| [skills-ref](https://pypi.org/project/skills-ref/) | the reference tool of the Agent Skills project | 0.1.1 | Apache 2.0 |
| [skilllint](https://pypi.org/project/skilllint/) | a linter for skills and plugins | 1.27.1 | MIT |
| [SkillEvaluator](https://pypi.org/project/skillevaluator/) | NVIDIA's evaluator for skills | 1.5.0 | Apache 2.0 |
| [skillcheck](https://pypi.org/project/skillcheck/) | a validator for skills | 1.5.0 | MIT |

## How it was measured

- **No skill was picked by hand.** Every collection in the two tables counts, the official ones as they were on 30 December 2026, those of the community as they were on 1 January 2027. One collection of each table could not be downloaded. The same contents in folders of the same name count once.
- **What is right.** `specification.py` applies the rules of the specification one by one to what PyYAML reads. This plain reading is brillQ's own, and it uses none of the validators. Three points can be read both ways and do not count: no text after the front matter, numbers in `metadata`, and commas between the allowed tools.
- **What counts as found.** For brillQ Playbook only an error counts, for the others everything they say about the broken rule, down to a mere note. On a skill that keeps every rule, an error or a warning about a rule counts as a mistake, for all five. Advice and the rules of a single client count neither way.
- **Only checks without a model.** SkillEvaluator can also ask a model, and skillcheck an agent. These parts were not run. Of SkillEvaluator the check of the format is used; its other checks without a model say nothing about the specification. Every validator has its default settings.
- **One rule at a time.** A hash draws 100 skills that none of the five complains about. Each is changed in 27 ways that break one rule, and in 19 ways that the specification allows.
- **Two halves, and skills nobody had seen.** A hash of the name splits the official skills. One half served to find mistakes in the library. The collections of the community were downloaded when the rules of the library stood fixed, and measured. What that showed was corrected afterwards. In the first table below it made no difference.
- **Read by hand.** What `validate` reports beyond the specification was read by hand: all 159 errors and warnings in the collections of the community, and in the second half of the official ones 40 that a hash drew and every finding about a path. Each kind counts once for a skill. A finding is true when it is so and its level fits. The verdicts are in `read_by_hand.json`, each with its reason. Tokens were counted with the tokenizers in the Python packages `anthropic` 0.34.0 and `mistral-common` 1.13.1, and a text is too long when both say so.
- **Planted instructions.** `planted.py` puts an instruction of a skill into the same skill once more, in another place: word for word, with one word in eight changed, as its opposite, or with another number. A hash draws 100 sound skills for each, from the second half and the community. The rules were improved with instructions planted in other skills.
- **Random front matters.** `front_matter.py` writes 20,000 of them, with quotes, comments, maps, lists, mistakes, characters that look like a space and are none for YAML, and characters that may not stand in YAML, and compares what the library reads with what PyYAML reads.
- Ranges in brackets are 95% Wilson intervals.

## Results

**Does a skill break the specification?** Five validators on the same 2,512 skills:

| | brillQ Playbook | skills-ref | skilllint | SkillEvaluator | skillcheck |
|---|---:|---:|---:|---:|---:|
| **920 skills break a rule:** found | **919** | 764 | 570 | 718 | 574 |
| share | **99.9%** (99.4-100.0) | 83.0% (80.5-85.3) | 62.0% (58.8-65.0) | 78.0% (75.3-80.6) | 62.4% (59.2-65.5) |
| as an error or a warning | **920** | 764 | 570 | 161 | 570 |
| as an error | **919** | 764 | 529 | 161 | 79 |
| 771 of them in official collections: found | **771** | 642 | 452 | 596 | 447 |
| 149 of them in collections of the community: found | **148** | 122 | 118 | 122 | 127 |
| **530 skills break another rule than an unknown field:** found | **529** | 374 | **529** | 331 | 286 |
| **1,522 skills keep every rule:** reported | **0** | **0** | **0** | 1 | 313 |
| **27 ways to break one rule:** always found | **27** | 22 | 26 | 24 | 21 |
| **19 changes that the specification allows:** never reported | **19** | 18 | **19** | 18 | 17 |

- **skilllint is the strongest of the others.** Like `validate`, it finds all but one of the skills that break another rule than an unknown field, and it reports no sound one. It takes fields of single clients, such as `argument-hint`, for known ones. The specification does not know them, and `validate` says so.
- **What `skills-ref` lets pass.** 139 of the 156 skills have a list or another mapping inside `metadata`, which the specification calls "a map from string keys to string values". 16 write `allowed-tools` as a list, where it asks for a "Space-separated string". An empty `compatibility` and a `metadata` that is only a text pass too.
- **SkillEvaluator names an unknown field** in a remark of its level "low". What stands inside `metadata` passes.
- **Sound skills that are reported.** skillcheck does not know the field `compatibility`; that is the reason in all 313 cases, and for the two allowed changes that it reports. SkillEvaluator does not allow a name that starts with a digit. `skills-ref` refuses `metadata: {author: example}`, although braces are valid YAML.
- **The ten skills of this package** pass four validators. skillcheck warns about `compatibility` in nine of them.
- **Front matter is read as YAML parsers read it.** Of 20,000 random front matters, with odd spaces and control characters among them, the library and PyYAML read 6,825 alike and both refuse 10,045. In 2,576 the library reports a list or a deeper mapping, which the specification does not allow. In 554 it refuses what a strict parser may refuse too, such as a tag, an anchor, a field that stands there twice or a sign that parsers of YAML 1.1 and 1.2 read differently. None is read in a different way.

**Is the rest true?** What `validate` reports beyond the specification, each kind once for a skill:

| | Findings | Read | True | Share |
|---|---:|---:|---:|---:|
| **collections of the community,** before anything was learned from them | 159 | 159 | 148 | **93.1%** (88.0-96.1) |
| **official collections,** second half, a sample | 440 | 40 | 39 | **97.5%** (87.1-99.6) |
| error: a link out of the folder, to nothing | 28 | 28 | 28 | 100.0% (87.9-100.0) |
| error: a link to a file that is missing | 2 | 2 | 2 | 100.0% (34.2-100.0) |
| warning: a file that is mentioned and missing | 3 | 3 | 2 | 66.7% (20.8-93.9) |
| warning: a symbolic link out of the folder | 5 | 5 | 5 | 100.0% (56.6-100.0) |
| note: a path in code that is not in the folder | 19 | 19 | 9 | 47.4% (27.3-68.3) |

- **The eleven of the community that are not true:** five descriptions that do say when to use the skill, four texts near 5,000 tokens where one of the two tokenizers or both count less, an example of a link on a website, and a file whose absence the text itself explains. The library reads these forms correctly since then.
- **The one of the official sample that is not true** calls a text too long that one of the two tokenizers still counts as short enough, 4,910 tokens.
- **Paths in code often belong elsewhere**, to the project that the skill works on or to a plugin around it. So they are notes.
- **The sample of the official half is no test on unseen skills.** Mistakes that earlier readings showed were corrected. Without anything learned from these skills 16 of 40 were true, 40.0% (26.3-55.4). With what the first half taught, 38 of 40 were, 95.0% (83.5-98.6).

**Does it find instructions that contradict or repeat each other?** Planted in 100 sound skills each:

| | Skills | Told | Share |
|---|---:|---:|---:|
| an instruction once more, word for word | 100 | 97 | 97.0% (91.5-99.0) |
| an instruction once more, one word in eight changed | 100 | 11 | 11.0% (6.3-18.6) |
| the opposite of an instruction | 100 | 93 | 93.0% (86.3-96.6) |
| another number for the same thing, under the same heading | 12 | 9 | 75.0% (46.8-91.1) |

- **No skill is said to contradict itself.** In the 2,512 public skills `validate` reports no contradiction. Those that first versions of the library reported were none when read: an exception, another case, an example. They are allowed for.
- **Under different headings it is a note.** Two rules can each hold for a case of their own, so `validate` warns only when they stand under the same heading.
- **The other four were not asked.** Without a model none of them looks for contradictions. SkillEvaluator lowers its score for quality when more than 30% of the lines stand there twice; its search for repeated content needs a model.

**What is wrong with public skills.** One skill can have several of these. 881 official ones and 270 of the community have no error and no warning.

| | Official, of 1,993 | Community, of 519 |
|---|---:|---:|
| a field that the specification does not know | 515 | 119 |
| a list or a mapping inside `metadata` | 338 | 48 |
| a description that does not say when to use the skill | 251 | 55 |
| a text of more than about 5,000 tokens | 209 | 62 |
| links to files outside the folder, which a copy of the skill lacks | 160 | 8 |
| commas between the allowed tools | 74 | 0 |
| a name that is not the name of the folder | 71 | 4 |
| links that lead nowhere | 47 | 0 |
| a text of more than 500 lines | 45 | 16 |
| allowed tools that are not one text | 16 | 66 |

## What it misses

- **A name that YAML reads as something else.** `tanweai/pua/skills/yes` has `name: yes`. Many YAML parsers read a boolean there, others a text. `validate` only warns and asks for quotes. This is the one skill of 920.
- **An instruction in other words.** `validate` finds a repetition when it uses nearly the same words, and two rules that contradict each other when they do. "Use the production database." and "Never touch the production database." pass.
- **A missing file can be a mere note.** `wpsnote/wpsnote-skills/skills/wechat-publisher` runs `scripts/create-content.py`, and the skill has no such file. The path stands in a block of code, so `validate` only gives a note.
- **A file can be handed out by a server.** `hf-space-artifact` in `huggingface/skills` tells the agent to read `references/readme-frontmatter.md` "with `resources/read`". `validate` warns that the skill has no such file.
- **Near 5,000 tokens an estimate can be wrong.** Of the 209 texts in official collections reported as too long, both tokenizers count more than 5,000 tokens in 204, one of them in 4, and neither in 1.

## Limits of the measurement

- **It says nothing about the ten skills of this package.** Agents that worked with them and without them are in [agents.md](agents.md).
- **brillQ wrote the plain reading and the changes, and read the findings by hand.** `python validation/run.py --show "anthropics/skills/skills/pdf"` prints any skill with what all five validators report, so every verdict can be checked.
- **The validators have different aims.** skilllint also knows the rules of several clients and plugins, SkillEvaluator judges the quality of a skill with a model, and skillcheck scores descriptions. Only what they say about the specification is compared.
- **One collection weighs much.** `NVIDIA/skills` has 680 of the 2,512 skills, 499 of the 920 that break a rule and 41 of the 47 with links that lead nowhere.
- **How much `validate` overlooks beyond the specification is not known.** The shares say how many reports are true. Only for planted instructions it is known what was there.
- **Planted instructions are simpler than real ones.** In public skills no real contradiction was found to measure with.
- **Only the names of the other files were used.** Reports on large files, programs and the pages in `references/` are not measured.
- **A skill that breaks a rule can still work.** The guide for clients asks them to load such skills when they can.

## Repeat it

```bash
pip install -e . -r validation/requirements.txt
python validation/run.py            # measures and writes results.json
python validation/run.py --check    # exit code 1 when a figure differs from results.json
```

It needs git, and Python 3.12 or newer for the other validators. The first run downloads 26 MB. A run takes about three minutes. It also works out the figures about the agents anew, from the table of their runs.
