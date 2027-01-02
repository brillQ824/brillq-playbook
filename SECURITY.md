# Security of brillQ Playbook

brillQ Playbook installs instructions that coding agents follow, and checks skills that others wrote. A security problem here is an instruction or an installation that harms the person who uses it.

## Report a vulnerability

Please do not open a public issue for it. Write to [hello@brillq.today](mailto:hello@brillq.today?subject=Security%20of%20brillq-playbook), or use **Report a vulnerability** on the [security page](https://github.com/brillQ-today/brillq-playbook/security) where GitHub shows that button.

A good report names the commit or version you used, the smallest input that shows the problem (made-up data, please), what happens, and what an attacker gains by it.

We aim to answer within five working days, to say whether we can repeat the problem and what happens next. The correction comes with a test that fails without it, and with your name in the changelog if you want it there. The date of publication is agreed with you.

## Versions we look after

The `main` branch and the latest release.

## What counts as a vulnerability

- a bundled skill whose instructions or code samples lead an agent to do harm, or to open a hole in the system it builds;
- an installation that overwrites or loses your changes, or writes outside the folder you chose;
- a skill made by a stranger that makes `validate` run something, read files outside the skill folder, or take endless time.

In every brillQ library also: a report page that runs a script or loads something, a report written over a file that is not an earlier report, input that reaches the terminal as a control sequence, and a small input that keeps the tool busy without end or fills the memory.

## What it touches

| | |
|---|---|
| Network | none |
| Files | `install` writes into the skills folder you choose, keeps its record there (`.brillq-playbook.json`) and moves folders that it replaces to `.skill-backups` next to it; `validate` reads the skill folders you name and no file outside them: where a link leaves the folder it only looks whether something is there, and of the folders next to a skill it only reads the names; `benchmark` reads the workspace and writes `benchmark.json` there. `--report FILE` writes one report, never over a file that is not an earlier report |
| Programs | none: scripts in skills are never run |
| Environment | `NO_COLOR`, `FORCE_COLOR`, `CLICOLOR_FORCE` and `TERM` for the colours, `BRILLQ_DEBUG` to show full errors |
| Data run as code | never: no `eval`, `exec` or `pickle` |
| Other packages | none at run time |

## Known limits

These follow from how the library works. They are not vulnerabilities, and the [README](README.md) has more of them; ideas for narrowing them are welcome as ordinary [issues](https://github.com/brillQ-today/brillq-playbook/issues).

- **A valid skill is not a safe skill.** The validator checks form, files, links and characters that nobody sees. Read the instructions and scripts of a skill before you give it to an agent, the way you would read code.
- **Agents follow skills with your rights.** What an agent does with a skill depends on the agent, its permissions and the model.

## Where the code comes from

Install brillQ Playbook from [this repository](https://github.com/brillQ-today/brillq-playbook). Releases on PyPI are built here, by the [release workflow](.github/workflows/release.yml), and PyPI names this repository as the publisher of each file. A package called `brillq-playbook` that does not show this, or that lies in another place, is not ours.
