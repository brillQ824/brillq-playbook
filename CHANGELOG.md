# Changelog

## 0.1.0

First public release.

- Ten Agent Skills for building agent systems: architecture, tools and MCP servers, context, file edits, approvals, budgets, tracing, prompt injection defence, evals and failure analysis, each with three test cases in `evals/evals.json`.
- `install` and `status` for `.agents/skills`, `.claude/skills` or any folder, in a project or the home folder, without overwriting local changes.
- `validate` for any Agent Skill: specification rules, front matter that strict parsers reject (read as YAML parsers read it, one-line maps included), descriptions, size, file references, unmentioned and risky files, eval files and name clashes, text that nobody sees, instructions that contradict each other or stand there twice, and what the Claude API refuses.
- The validator measured on 2,512 public skills, next to four others, among them the reference tool of the specification (`validation/`).
- Agents of three open models measured with the skills and without them, in 900 runs that programs judge (`validation/agents.md`). When a task names every requirement, the skills make no measurable difference for these models. When a request leaves requirements out, a run meets 36.9% of those on average with the skill and 30.4% without it, which could still be chance.
- `benchmark` to aggregate graded runs with and without a skill into `benchmark.json`, with the 95% interval of the difference and the assertions that tell the configurations apart. Only real marks count: a value that is none stops the command, and an assertion without a mark is listed as not graded.
- `brillq-playbook demo`: a tour on built-in sample data that needs no setup, and an overview when the command is run without arguments.
- Coloured output on terminals (switched off by `NO_COLOR`), one-line messages instead of tracebacks for wrong input, and `python -m brillq_playbook` as a second way to start the tool.
- Visual reports: `brillq-playbook validate path/to/skills --report skills.html` saves the result as an animated picture (`.svg`) or a self-contained page (`.html`), in light and dark.
