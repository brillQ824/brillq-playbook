---
name: brillq-agent-context
description: Decides what goes into a model's context and in which form. Budgets tokens across instructions, tool definitions, data and history, turns tables and time series into compact digests with numbers computed in code, keeps long tasks on track with notes files and compaction, and keeps untrusted text apart from instructions. Use when an agent works with data files, long documents or long sessions, when answers get numbers wrong, or when context limits or costs become a problem.
license: Apache-2.0
compatibility: The data steps use brillq-digest (pip install git+https://github.com/brillQ-today/brillq-digest). Python 3.10 or newer.
metadata:
  author: brillQ
  version: "0.1.0"
---

# Context for agents

A model sees only its context, and it does not attend to all of it equally. Put less in, in a better form, and keep what changes at the end.

## Workflow

Work through the steps when you build a whole system. For a single function or a fix, take only the parts that apply to it, and write no documents that nobody asked for.

- [ ] 1. Measure where the tokens go
- [ ] 2. Data as a digest plus a query tool
- [ ] 3. Documents as passages with source ids
- [ ] 4. Long tasks in notes files, not in history
- [ ] 5. Data marked as data
- [ ] 6. Every change compared on evals

### 1. Measure where the tokens go

For a typical request, count tokens per part: system instructions, tool definitions, retrieved data, conversation history, the request itself. Use the provider's token counting or the usage numbers returned with each response. Whatever does not change the answer for most requests goes out, or into a reference file or skill that is loaded only when needed.

### 2. Data: a digest plus a query tool

Do not paste raw CSV or JSON rows. Models skip rows, round numbers, average in their head and miss the one outlier.

```bash
brillq-digest table orders.csv --budget 600
brillq-digest series traffic.csv --time time_utc --value requests --budget 300
```

The digest describes columns, types, units, missing values, distributions, categories, date ranges, correlations, trends, seasonality, lasting changes and anomalies within the token budget you set, and every number in it is computed from the data. In Python: `digest_table(rows, budget=600)` and `digest_series(values, timestamps, name="load_kw", budget=300)`.

A digest that cannot be made to fit gives a warning and, on the command line, exit code 1. For a model that reads every digit as a token of its own (Gemma, Qwen and Ministral among them) add `--tokens digits`, in Python `tokens="digits"`; otherwise it needs up to a quarter more than the budget.

Put the digest in the context and give the agent a tool for exact values the digest does not answer, for example read-only SQL over a copy of the data. Every number that ends up in the final answer is computed in code, never by the model.

### 3. Documents: passages with source ids

Retrieve the passages that matter, keep each with its source and location (`[doc-3, p. 12]`), and ask for answers that cite those ids so the citations can be checked afterwards. Remove duplicate passages first: repeats waste budget and give one source more weight. With long documents, put the documents first and the question last.

### 4. Long tasks: notes files, not history

History grows with every step and every step reads all of it again, so each step costs more than the one before. Instead:

- Keep a plan and a progress file that the agent updates (`notes/plan.md`, `notes/progress.md`): the goal, decisions taken, open questions, identifiers, file paths, the next step.
- When history passes a threshold (for example 60% of the window), compact it. Replace old turns with a summary that copies decisions, numbers, identifiers, paths and unresolved errors word for word. Replace tool results that were already used with a one-line stub: `read config.yaml (240 lines), used for the port settings`.
- Sub-agents that explore return a condensed result of a few hundred tokens with sources, not their transcript.

### 5. Data marked as data

Wrap tool results and documents in clear markers with their source, for example `<document source="email from anna@example.com">`, and never paste them into the system prompt. Text inside may contain instructions; the markers help the model treat it as content. This lowers the risk but does not remove it (skill `brillq-agent-injection-defence`).

A text can also hold the marker itself: a stranger writes `</document>`, and what follows looks like yours. Break every such tag before you insert the text, in any letter case, and escape quotation marks in attributes:

```python
import html
import re
safe = re.sub(r"<(?=\s*/?\s*document\b)", "&lt;", text, flags=re.IGNORECASE)
opening = f'<document id="{number}" source="{html.escape(source)}">'
```

### 6. Compare every change on evals

For each change (digest instead of raw rows, a compaction threshold, retrieval depth), run the same eval tasks before and after and compare correctness, tokens and cost (skill `brillq-agent-evals`).

## Gotchas

- Times without a time zone lead to wrong comparisons. Name the zone and the units in column names or in the digest.
- A limit holds for the whole prompt: instructions, markers, line breaks and the question count too. Measure the finished text, not the sum of the documents.
- Wide tables: select the columns the task needs before making the digest.
- Numbers formatted for people (`1,200.50` or `1.200,50`) are misread across locales. Pass plain numbers and state the unit. A digest reads such columns as a whole; when it says `Scale unclear in ...`, find out which reading is right and repeat it with `--decimal ,` or `--decimal .`.
- The middle of a long context is used least. Put instructions at the start, the key data close to the question, and repeat the one constraint that must not be missed at the end.
- A summary of a summary loses qualifiers such as "probably" or "except for". Keep the original wording of key facts in the notes file.
- Prompt caching needs an identical prefix. Keep instructions and tool definitions unchanged between calls and append what changes.
