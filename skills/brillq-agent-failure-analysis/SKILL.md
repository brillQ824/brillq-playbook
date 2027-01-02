---
name: brillq-agent-failure-analysis
description: Finds why an agent or a team of agents failed a task. Collects the full run, classifies the failure, locates the decisive step (the earliest step after which the task could no longer succeed) and the agent responsible with brillq-culprit evidence and an optional model judge, confirms it by replaying the run with that step corrected, and turns the result into a fix and a new eval task. Use when a multi-agent or tool-using run produced a wrong result, looped, stopped early or did something harmful, and the last agent to act is not obviously the cause.
license: Apache-2.0
compatibility: The analysis uses brillq-culprit (pip install git+https://github.com/brillQ-today/brillq-culprit), Python 3.10 or newer. Reads chat logs with agent names, OpenAI and Anthropic message lists, OTLP JSON traces and JSON lines.
metadata:
  author: brillQ
  version: "0.1.0"
---

# Failure analysis for agent runs

When a team of agents gets a task wrong, the agent that spoke last is rarely the cause. One agent could not reach a source and quietly assumed the numbers, the next computed correctly with them, a third checked the arithmetic and approved. Fixing the last agent changes nothing. Find the decisive step: the earliest one after which success was no longer possible.

## Workflow

For one short run, steps 3 and 4 are enough.

- [ ] 1. Get the whole run
- [ ] 2. Classify the failure
- [ ] 3. Shortlist the decisive step
- [ ] 4. Read the shortlisted steps
- [ ] 5. Confirm by replay
- [ ] 6. Fix, and keep the case

### 1. Get the whole run

You need every message with its agent name, every tool call with arguments and results (including errors), in order, plus the task and, if known, the correct answer. A trace from tracing (skill `brillq-agent-tracing`) exported as OTLP JSON works, as do chat logs and message lists. A final answer without the steps is not enough to analyse.

### 2. Classify the failure

| Class | Sign |
|---|---|
| Wrong result | the run finished with an answer or state that fails the done check |
| No result | it looped, hit a budget, or stopped early |
| Harmful action | it sent, paid, deleted or exposed something it should not have |
| Crash | an exception ended it |

Crashes and budget stops point at their own step; analyse them like wrong results only if the cause came earlier.

### 3. Shortlist the decisive step

```bash
brillq-culprit analyze run.json --question "the task" --expected "the correct answer"
```

It names the three most probable causes, each with its evidence and an estimated chance. Evidence is: failed or empty tool calls (blamed on the step that made the call), calls that were requested and never executed, agents proceeding on assumptions, placeholder or simulated data, values no earlier step or tool produced, failures treated as success, repeated actions, and with the correct answer, where the wrong value first appeared and where a correct value was available but not used. Mark agents that only run tools with `--tool-agent name`, so their failures are blamed on the agent that asked for them, and tools that return nothing when all is well with `--silent-tool name`.

It speaks of a "Decisive step" when it has strong evidence (a proof, or two kinds of signs that agree) and a chance of 50% or more, otherwise of a "Possible cause", which is a lead and no finding. "No evidence in the log" means that only the kind of step speaks for it. When you know which calls solve the task, from a test or a run that went well, `--expected-calls calls.json` compares the run with them; that finds wrong decisions whose calls succeeded.

For mistakes that leave no textual trace (the wrong link chosen, the wrong plan), add a model judge that chooses among the shortlisted steps:

```bash
brillq-culprit analyze run.json --judge mypackage.judges:judge --protocol shortlist
```

where `judge` is any function from prompt to text.

### 4. Read the shortlisted steps

Read all three in the run yourself, the first one first. For each, ask: if this step had been right, would the rest of the run have succeeded? The answer is the earliest step where the answer is yes.

### 5. Confirm by replay

If the system can be rerun from a saved state, correct only the candidate step (the tool result it should have received, the message it should have written) and replay the rest. If the task now succeeds, the attribution is confirmed; if not, try the next candidate. In Python, `confirm` automates this with a replay function you provide.

### 6. Fix, and keep the case

Choose the fix at the level of the cause:

| Cause | Fix |
|---|---|
| tool failed and the agent went on | make the tool error explicit; instruct agents to stop or report, never to assume |
| agent invented data | require sources for numbers; check values against tool outputs in code |
| wrong tool or arguments | improve the tool description or schema (skill `brillq-agent-tools`) |
| lost constraint in a handoff | pass a written brief with constraints (skill `brillq-agent-architecture`) |
| loop | loop limits and better status results (skill `brillq-agent-budgets`) |

Add the failed run as a task to the eval set (skill `brillq-agent-evals`) so the fix is checked and stays fixed.

## Gotchas

- Evidence rules find mistakes that leave marks (errors, "let's assume", values from nowhere, repetition). Judgement errors that look like normal work need a judge or a person, and so do runs in which every action is one line, such as clicks on a page.
- The percentages are estimates from other runs. Report the evidence, not only the number.
- Automatic attribution is a shortlist, not a verdict. On the Who&When benchmark (Zhang et al., ICML 2025) the methods of its authors find the decisive step in well under half of the runs; brillq-culprit's own measured results are in its README.
- A checker agent that approved a wrong result shares the blame but is rarely the decisive step; the error existed before it.
- Keep failure counts by class and cause across runs. Ten failures with one cause are one fix; ten different causes point at the architecture.
