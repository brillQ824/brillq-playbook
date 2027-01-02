# Test coverage of brillQ Playbook

**99.9% of all lines and branches are run by the tests**: 2,862 of 2,863 lines and 1,136 of 1,138 branches.

- Commit: [`c52bafd`](https://github.com/brillQ-today/brillq-playbook/commit/c52bafdd40229721dc8dad08aa14123c8e11f9bb)
- Test run: [number 53331840453](https://github.com/brillQ-today/brillq-playbook/actions/runs/53331840453)
- 8 runs counted together: Linux with Python 3.10 to 3.15 · Windows with Python 3.13 · macOS with Python 3.13

| File | Covered | Lines | Branches | Not reached |
|---|--:|--:|--:|---|
| [`brillq_playbook/install.py`](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/install.py) | 99.3% | 198 of 199 | 67 of 68 | [179](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/install.py#L179), [181](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/install.py#L181) |
| [`brillq_playbook/frontmatter.py`](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/frontmatter.py) | 99.9% | 549 of 549 | 255 of 256 | [462](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/frontmatter.py#L462) |
| [`brillq_playbook/__init__.py`](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/__init__.py) | 100.0% | 6 of 6 | 0 of 0 |  |
| [`brillq_playbook/__main__.py`](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/__main__.py) | 100.0% | 4 of 4 | 2 of 2 |  |
| [`brillq_playbook/_console.py`](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/_console.py) | 100.0% | 243 of 243 | 68 of 68 |  |
| [`brillq_playbook/_stage.py`](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/_stage.py) | 100.0% | 254 of 254 | 68 of 68 |  |
| [`brillq_playbook/benchmark.py`](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/benchmark.py) | 100.0% | 292 of 292 | 136 of 136 |  |
| [`brillq_playbook/cli.py`](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/cli.py) | 100.0% | 126 of 126 | 40 of 40 |  |
| [`brillq_playbook/consistency.py`](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/consistency.py) | 100.0% | 397 of 397 | 166 of 166 |  |
| [`brillq_playbook/demo.py`](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/demo.py) | 100.0% | 47 of 47 | 8 of 8 |  |
| [`brillq_playbook/tokens.py`](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/tokens.py) | 100.0% | 15 of 15 | 2 of 2 |  |
| [`brillq_playbook/unseen.py`](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/unseen.py) | 100.0% | 31 of 31 | 10 of 10 |  |
| [`brillq_playbook/validate.py`](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/validate.py) | 100.0% | 584 of 584 | 286 of 286 |  |
| [`brillq_playbook/visual.py`](https://github.com/brillQ-today/brillq-playbook/blob/c52bafdd40229721dc8dad08aa14123c8e11f9bb/src/brillq_playbook/visual.py) | 100.0% | 116 of 116 | 28 of 28 |  |

A branch is each way that a condition or a loop can go. The page is written by the [test workflow](https://github.com/brillQ-today/brillq-playbook/actions/workflows/ci.yml) after every push to `main`. The same measurement on your machine:

```bash
git clone https://github.com/brillQ-today/brillq-playbook && cd brillq-playbook
python -m pip install -e . --group test
python -m coverage run -m pytest
python -m coverage combine
python -m coverage report
```
