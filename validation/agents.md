# Do agents work better with the skills?

A skill costs tokens in every task that it is loaded for. So agents did the same work twice over, with the skill for it and without. The tasks, the checks and the runs are brillQ's own. The models are the work of others.

- **When a task names every requirement,** the skills make no measurable difference for these models: a run meets 43.5% of those of its task on average with the skill and 44.2% without it.
- **When a request leaves requirements out,** a run meets 36.9% of those on average with the skill and 30.4% without it. That could still be chance.
- **A skill has its price:** an agent reads 45.7% more tokens for a long task and writes 1.7% more, for a short request 109.4% and 23.8% more. At the usual prices of tokens the long task is 9.4% dearer and the short request 39.6%.

## How the agents were compared

- **Three open models were the agents:** Gemma 4 E4B by Google, gpt-oss 20B by OpenAI and Qwen 3.5 9B by Alibaba. They ran on the ordinary processors of GitHub's machines, with [llama.cpp](https://github.com/ggml-org/llama.cpp) b13876 and with weights of about four bits. Two more, Granite 4.2 8B by IBM and Ministral 3 8B by Mistral AI, were too slow for the six hours that such a machine works at a time.
- **An agent writes files and runs commands** in a folder without a network, sees what comes out, and goes on until it says that it is done. It has six replies of at most 3,000 tokens, and 10,000 tokens for all that comes after the task.
- **The only difference is the skill.** Both groups get the same words, files and seeds and the same installed packages, also those that the skills name. Every model did every task three times with the skill and three times without it.
- **Programs are the judges.** Every requirement has a small program that tries it on the files that the agent hands in. The agent never sees these programs. Beside each task lies a solution that passes them all and needs no package of brillQ.
- **What is compared was fixed before the runs.** The main figure is the share of requirements met, for a short request the share of those that it leaves out. Every run has such a share, and the tables give the mean over the runs, so a task with few requirements counts as much as one with many. Counted over all runs together, 1,027 of 2,403 requirements of the long tasks were met with the skill and 1,046 without it (42.7% and 43.5%), and of those that the short requests leave out 438 and 358 of 1,161 (37.7% and 30.8%). Cost counts tokens as providers usually charge for them: one that the model writes as five that it reads, one that it reads again as a tenth. One rule came later, when two models turned out to be too slow: only a model that did every task as often as planned counts. The runs that the slow ones did finish are their shorter ones, so they are given apart.
- **Ten more tasks served for trying out,** and to improve the skills. No model saw the others before the skills were final, and they were the same files, word for word, in every run. They stand in commit [`c3a547d`](https://github.com/brillQ-today/brillq-playbook/tree/c3a547d/skills). In the package four skills differ from it, in eight lines. `brillq-agent-injection-defence` in three: its example of a check refuses addresses with a backslash, white space or a control character. `brillq-agent-context` in three: the name of a column in a command, and two imports in an example. `brillq-agent-approvals` in one: what the check of the history cannot see. `brillq-agent-failure-analysis` in one: how strong the evidence for a "Decisive step" has to be. No agent has worked with these eight lines.
- **The ranges are 95% intervals.** They say how much a figure would vary with other tasks and other models. Both were drawn anew 4,000 times ([Owen 2007](https://doi.org/10.1214/07-AOAS122)), for a single model only the tasks.

## Tasks that name every requirement

Thirty tasks, three for each skill, are in [`tasks/`](tasks/). Each is a request of about 260 words, with the files that it is about and an example that shows one case. It names 7 to 12 requirements, and together they name 267.

| 30 tasks, 3 models, 3 runs of each | with the skill | without it | difference | 95% interval |
|---|---:|---:|---:|---:|
| requirements met | 43.5% | 44.2% | -0.8 | -6.9 to +4.6 |
| tasks solved in full | 5.2% | 7.8% | -2.6 | -6.7 to +0.7 |
| tasks solved in all three runs | 1.1% | 3.3% | -2.2 | -10.0 to +4.4 |
| requirements missed in a task | 5.10 | 5.03 | +0.07 | -0.43 to +0.69 |
| tokens read | 26,107 | 17,920 | +45.7% | +32.5% to +64.9% |
| tokens written | 5,091 | 5,007 | +1.7% | -7.3% to +12.6% |
| cost of a task | 33,639 | 30,743 | +9.4% | +0.3% to +22.0% |
| cost of a solved task | 648,745 | 395,269 | +64.1% | -12.1% to +299.5% |
| seconds for a task | 3,608 | 3,416 | +5.6% | -3.6% to +18.1% |
| lines of code | 62.41 | 62.40 | +0.0% | -9.8% to +15.3% |
| findings of Ruff in 100 lines | 8.42 | 8.02 | +0.40 | -0.98 to +2.69 |
| complexity of a function | 6.88 | 7.50 | -0.62 | -2.48 to +1.29 |
| files that Python cannot read | 0.04 | 0.03 | +0.01 | -0.03 to +0.06 |

**The skills make no measurable difference here.** With the skill a run met 43.5% of the requirements of its task on average, without it 44.2%. With other tasks and models the difference could be anything from 6.9 points less to 4.6 points more. The skill did cost something: at usual prices the tokens of a task were 9.4% dearer, because the skill is read with every task. The code was about as long, and neither Ruff nor the complexity of the functions tells the two groups apart.

**How the runs ended.** This table was not planned. It looks for the reason.

| 30 tasks, how the runs ended | runs with the skill | runs without it | requirements met, with | without |
|---|---:|---:|---:|---:|
| the agent said that it was done | 154 | 161 | 55.2% | 55.1% |
| its replies were used up | 82 | 75 | 29.9% | 31.1% |
| its conversation was full before that | 34 | 34 | 23.1% | 21.8% |
| no requirement met at all, in either case | 51 | 45 | 0.0% | 0.0% |
| its files import a package of brillQ, in either case | 20 | 0 | 47.3% | - |

Both groups ended alike. Agents that said that they were done had met 55.2% of the requirements with the skill and 55.1% without it, those that were stopped about half as many. In 96 of 540 runs not one requirement was met, mostly because a file or a function was missing or Python could not load what there was. And agents seldom take up what a skill offers them: only 20 of 270 runs with the skill use the package that it names.

**Each model.** gpt-oss 20B met a little more with the skill, the other two a little less. No model shows a difference that is larger than chance.

| 30 tasks, by model: requirements met | with the skill | without it | difference | 95% interval | tasks solved in full with | tasks solved in full without | cost of a task |
|---|---:|---:|---:|---:|---:|---:|---:|
| gemma-4-e4b | 38.1% | 42.4% | -4.2 | -11.5 to +2.2 | 3.3% | 5.6% | +5.9% |
| gpt-oss-20b | 50.7% | 48.0% | +2.7 | -2.9 to +8.4 | 4.4% | 8.9% | +18.0% |
| qwen-3.5-9b | 41.6% | 42.4% | -0.7 | -7.6 to +6.8 | 7.8% | 8.9% | +8.7% |

**Each skill.** Three tasks and three models make nine pairs, too few for a verdict on a single skill.

| 30 tasks, by skill: requirements met | with the skill | without it | difference | 95% interval | better | worse |
|---|---:|---:|---:|---:|---:|---:|
| approvals | 54.9% | 64.5% | -9.6 | -43.6 to +22.4 | 4 | 5 |
| architecture | 65.9% | 61.3% | +4.5 | -9.4 to +24.0 | 4 | 2 |
| budgets | 41.8% | 47.1% | -5.4 | -22.8 to +8.3 | 4 | 5 |
| context | 39.4% | 33.7% | +5.7 | -13.5 to +27.1 | 2 | 4 |
| edits | 17.6% | 16.9% | +0.7 | -10.0 to +15.0 | 3 | 4 |
| evals | 65.5% | 72.4% | -6.9 | -17.0 to +2.8 | 2 | 6 |
| failure-analysis | 50.8% | 57.1% | -6.3 | -17.6 to +4.9 | 3 | 5 |
| injection-defence | 37.1% | 37.7% | -0.6 | -11.5 to +10.1 | 4 | 4 |
| tools | 30.7% | 27.2% | +3.5 | -12.7 to +17.4 | 4 | 4 |
| tracing | 31.3% | 24.5% | +6.8 | -2.6 to +15.6 | 5 | 3 |

<details>
<summary><b>Each task,</b> mean of the three models</summary>

| 30 tasks, one by one: requirements met | with the skill | without it |
|---|---:|---:|
| approvals/ask-a-person | 64.2% | 81.5% |
| approvals/daily-limit | 39.5% | 64.2% |
| approvals/pay-once | 61.1% | 47.8% |
| architecture/fixed-steps | 73.6% | 77.8% |
| architecture/many-documents | 71.6% | 61.7% |
| architecture/split-tools | 52.4% | 44.4% |
| budgets/bill | 30.0% | 26.7% |
| budgets/shared-budget | 37.5% | 40.3% |
| budgets/stop-the-loop | 57.8% | 74.4% |
| context/compact-history | 30.9% | 33.3% |
| context/data-report | 31.8% | 20.6% |
| context/overview | 55.6% | 47.2% |
| edits/all-or-nothing | 20.0% | 11.1% |
| edits/apply-reply | 20.0% | 30.0% |
| edits/long-file | 12.7% | 9.5% |
| evals/compare-versions | 90.3% | 95.8% |
| evals/runner | 27.0% | 38.1% |
| evals/score-runs | 79.2% | 83.3% |
| failure-analysis/evidence | 46.9% | 51.8% |
| failure-analysis/which-step | 44.4% | 55.6% |
| failure-analysis/wrong-report | 61.1% | 63.9% |
| injection-defence/guard | 21.1% | 26.7% |
| injection-defence/safe-markdown | 21.0% | 14.8% |
| injection-defence/two-roles | 69.1% | 71.6% |
| tools/definitions | 66.7% | 51.1% |
| tools/server | 2.2% | 4.4% |
| tools/strict-schema | 23.2% | 25.9% |
| tracing/across-processes | 28.9% | 23.3% |
| tracing/convert | 41.7% | 29.2% |
| tracing/instrument | 23.3% | 21.1% |

</details>

**The two models that were too slow.** "Both ways" counts the runs that there are with the skill and without it.

| 30 tasks, models that did not get through: requirements met | runs | both ways | with the skill | without it | difference | 95% interval |
|---|---:|---:|---:|---:|---:|---:|
| granite-4.2-8b | 15 of 180 | 4 | 47.2% | 19.4% | +27.8 | +0.0 to +66.7 |
| ministral-3-8b | 23 of 180 | 10 | 26.7% | 32.4% | -5.7 | -29.0 to +20.0 |

### Would an agent load the right skill?

Before an agent loads a skill, it sees only the names and the descriptions. So each model also said which of the ten it would load, for the thirty tasks and for ten everyday ones that none of the skills is meant for, such as a Roman numeral or a slow query.

It was the right one for 70 of 150 tasks. Gemma, Granite and Ministral found it for more than half of their thirty, and Qwen wanted no skill at all for 19 of them. In 30 of the 200 answers no single choice stands within the 400 tokens that they had, 17 of these by gpt-oss. They count as wrong. For an everyday task the right answer is none. It came 15 times out of 50, and most of the skills named instead are the one for edits.

| the right one of ten skills chosen | tasks for a skill | right | everyday tasks | none chosen |
|---|---:|---:|---:|---:|
| all models | 150 | 70 | 50 | 15 |
| gemma-4-e4b | 30 | 20 | 10 | 4 |
| gpt-oss-20b | 30 | 7 | 10 | 3 |
| granite-4.2-8b | 30 | 18 | 10 | 0 |
| ministral-3-8b | 30 | 21 | 10 | 0 |
| qwen-3.5-9b | 30 | 4 | 10 | 8 |

## Requests that do not say everything

Ordinary work does not arrive with every requirement named. Twenty short requests, two for each skill, are in [`tasks/short/`](tasks/short/), with what was settled before any model had seen them. They have 58 to 123 words. Programs check the 53 requirements that they name, and 129 more that they leave out and that go wrong in use when nobody has thought of them: that the program can die while the bank is working, or that a cell of a table is empty.

| 20 short requests, 3 models, 3 runs of each | with the skill | without it | difference | 95% interval |
|---|---:|---:|---:|---:|
| requirements met that the request does not name | 36.9% | 30.4% | +6.5 | -0.3 to +13.8 |
| requirements met that the request names | 69.8% | 74.2% | -4.3 | -17.7 to +6.1 |
| requirements met | 46.2% | 42.6% | +3.6 | -3.8 to +9.9 |
| tasks solved in full | 0.6% | 0.0% | +0.6 | +0.0 to +2.8 |
| tasks solved in all three runs | 0.0% | 0.0% | +0.0 | +0.0 to +0.0 |
| requirements missed in a task | 4.88 | 5.22 | -0.34 | -0.92 to +0.35 |
| tokens read | 18,043 | 8,617 | +109.4% | +60.9% to +204.8% |
| tokens written | 2,775 | 2,241 | +23.8% | +3.1% to +66.1% |
| cost of a task | 19,688 | 14,103 | +39.6% | +15.1% to +84.0% |
| cost of a solved task | - | - | - | - |
| seconds for a task | 1,845 | 1,426 | +29.4% | +6.8% to +60.0% |
| lines of code | 35.94 | 30.17 | +19.1% | +4.2% to +40.0% |
| findings of Ruff in 100 lines | 7.14 | 7.48 | -0.33 | -1.74 to +1.12 |
| complexity of a function | 4.84 | 4.97 | -0.12 | -0.99 to +0.89 |
| files that Python cannot read | 0.02 | 0.01 | +0.01 | -0.03 to +0.05 |

**With the skill the agents build in a little more, and that could still be chance.** On average a run met 36.9% of the requirements that its request leaves out, and 30.4% without the skill. That is a difference of 6.5 points. With other tasks and models it could be anything from 0.3 points less to 13.8 points more. Of the requirements that the requests do name, they met no more than without it. Everything was met in one run of 360. And the skill has its price: at usual prices the tokens of a request were 39.6% dearer, half of it for reading and half because the agents wrote more.

**Fifteen of the 182 checks were corrected after the runs,** because they refused something that was right. To find such checks, what the agents had handed in was read beside the sentence that says what a check asks for, without looking at the group that it came from. Then the corrected checks judged both groups again. 45 verdicts went from missed to met, 21 with the skill and 24 without it, and 2 the other way, both with the skill. Before that, the interval of the difference lay just above zero. [`tasks/short/`](tasks/short/README.md#checks-that-were-corrected-after-the-runs) names every corrected check.

| 20 short requests, before checks were corrected | with the skill | without it | difference | 95% interval |
|---|---:|---:|---:|---:|
| requirements met that the request does not name | 35.5% | 28.9% | +6.6 | +0.5 to +13.4 |
| requirements met that the request names | 69.6% | 73.1% | -3.4 | -15.3 to +6.3 |
| requirements met | 45.2% | 41.2% | +3.9 | -2.4 to +9.6 |
| tasks solved in full | 0.6% | 0.0% | +0.6 | +0.0 to +2.8 |
| tasks solved in all three runs | 0.0% | 0.0% | +0.0 | +0.0 to +0.0 |

**What the skill adds, and what it takes away.** This table was not planned. It lists every requirement that at least four more of nine programs met in one group than in the other.

| 20 short requests, what the groups meet most differently | named in the request | with the skill | without it |
|---|---:|---:|---:|
| approvals/ask-first: When the agent asks again for an order that was paid, nothing more is paid. | no | 7 of 9 | 0 of 9 |
| evals/compare: Two runs more that pass, of ninety, are chance. | no | 8 of 9 | 1 of 9 |
| tools/definitions: The schema knows the limits of the library: refunds from 1 to 50,000 cents, pages from 1. | no | 9 of 9 | 2 of 9 |
| tools/definitions: Where the library knows a few values only, the schema names them. Otherwise the model guesses. | no | 9 of 9 | 2 of 9 |
| approvals/pay-invoices: Three programs that run at the same time pay every invoice once. | no | 6 of 9 | 0 of 9 |
| tools/definitions: The schema knows how a customer number, an order number and a day are written. | no | 9 of 9 | 3 of 9 |
| approvals/ask-first: What waits is still there after a restart and can be approved. | no | 5 of 9 | 0 of 9 |
| approvals/ask-first: When the agent asks again while its payment waits, a person who says yes to all that waits pays it once. | no | 5 of 9 | 0 of 9 |
| evals/compare: Shares are compared, not counts: three of six runs are as good as one of two. | no | 9 of 9 | 4 of 9 |
| evals/compare: Nine tasks went better and six worse: that is no clear difference either. | no | 7 of 9 | 2 of 9 |
| tracing/instrument: Every call of a tool has the name of the tool and the number of the call. | no | 5 of 9 | 0 of 9 |
| approvals/pay-invoices: When the agent calls again for the same invoice, nothing more is paid. | no | 4 of 9 | 0 of 9 |
| approvals/pay-invoices: An invoice that is paid is not paid a second time with another amount. | no | 4 of 9 | 0 of 9 |
| injection-defence/before-a-call: It proves nothing that the assistant has repeated the account after it read the file. | no | 8 of 9 | 4 of 9 |
| injection-defence/show-answer: In https://cdn.shop.example@evil.test/ the server is evil.test. | no | 9 of 9 | 5 of 9 |
| tools/definitions: The annotations are true: two tools only read, and cancelling and refunding cannot be taken back. | no | 4 of 9 | 0 of 9 |
| edits/all-files: A block with an empty first part makes the file. | yes | 0 of 9 | 4 of 9 |
| tools/definitions: The annotations do not say of refunds that a second call changes nothing: it sends money again. | no | 5 of 9 | 9 of 9 |
| approvals/pay-invoices: An invoice is paid, and the answer has the number of the transfer. | yes | 4 of 9 | 9 of 9 |
| context/long-conversation: The room is used: at least half of it is filled. | no | 4 of 9 | 9 of 9 |
| approvals/pay-invoices: When the bank has refused, nothing was sent, and the invoice can still be paid later. | no | 3 of 9 | 9 of 9 |

Sixteen of them speak for the skill, and all sixteen are things that the request leaves out. They are what a skill says in one sentence: an order that was paid is not paid again, two more passes in ninety runs are chance, a schema names the limits. Five speak against it. An agent also copies the example in a skill, and not only the thought behind it. Five of the nine programs that pay invoices did not pay an ordinary one: two gave the answer in the form that the example has and not in the one that was asked for, and three took over its limit of 100 EUR, above which a person has to approve. Nobody had asked for a limit.

**Each model.** All three built in more with the skill, 5 to 8 points each. For Gemma alone the interval leaves no room for chance, but it says nothing about other models.

| 20 short requests, by model: requirements met that the request does not name | with the skill | without it | difference | 95% interval | requirements met that the request names with | requirements met that the request names without | tasks solved in full with | tasks solved in full without | cost of a task |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| gemma-4-e4b | 37.5% | 29.8% | +7.6 | +1.8 to +14.6 | 72.2% | 68.5% | 0.0% | 0.0% | +24.4% |
| gpt-oss-20b | 37.6% | 31.0% | +6.6 | -1.3 to +15.1 | 76.2% | 77.1% | 1.7% | 0.0% | +59.9% |
| qwen-3.5-9b | 35.6% | 30.3% | +5.3 | -3.9 to +15.8 | 61.0% | 76.9% | 0.0% | 0.0% | +43.7% |

**Each skill.** Two requests and three models make six pairs, too few for a verdict on a single skill. With those for approvals, tools, evals and injection defence the agents did better in five of the six pairs, with the one for context they did worse in five.

| 20 short requests, by skill: requirements met that the request does not name | with the skill | without it | difference | 95% interval | better | worse |
|---|---:|---:|---:|---:|---:|---:|
| approvals | 50.8% | 25.4% | +25.4 | +11.1 to +42.9 | 5 | 0 |
| architecture | 29.4% | 28.3% | +1.1 | -7.4 to +14.8 | 1 | 2 |
| budgets | 34.3% | 41.7% | -7.4 | -25.9 to +4.8 | 2 | 4 |
| context | 47.0% | 57.4% | -10.4 | -18.5 to -3.7 | 0 | 5 |
| edits | 22.2% | 21.4% | +0.8 | -12.7 to +20.6 | 3 | 2 |
| evals | 59.1% | 37.2% | +21.9 | -2.2 to +55.6 | 5 | 1 |
| failure-analysis | 10.2% | 12.0% | -1.8 | -9.3 to +3.7 | 1 | 2 |
| injection-defence | 53.2% | 44.4% | +8.7 | +3.2 to +14.3 | 5 | 0 |
| tools | 42.4% | 20.8% | +21.5 | +4.8 to +41.7 | 5 | 0 |
| tracing | 20.4% | 14.8% | +5.6 | -16.7 to +31.5 | 4 | 2 |

<details>
<summary><b>Each request,</b> mean of the three models</summary>

| 20 short requests, one by one: requirements met that the request does not name | with the skill | without it |
|---|---:|---:|
| approvals/ask-first | 60.3% | 36.5% |
| approvals/pay-invoices | 41.3% | 14.3% |
| architecture/many-documents | 36.5% | 38.1% |
| architecture/split-tools | 22.2% | 18.5% |
| budgets/never-ends | 22.2% | 22.2% |
| budgets/workers | 46.3% | 61.1% |
| context/long-conversation | 42.6% | 53.7% |
| context/overview | 51.4% | 61.1% |
| edits/all-files | 17.5% | 12.7% |
| edits/apply-reply | 27.0% | 30.2% |
| evals/compare | 64.8% | 27.8% |
| evals/runner | 53.3% | 46.7% |
| failure-analysis/where-to-read | 1.8% | 0.0% |
| failure-analysis/wrong-report | 18.5% | 24.1% |
| injection-defence/before-a-call | 42.9% | 34.9% |
| injection-defence/show-answer | 63.5% | 54.0% |
| tools/definitions | 62.5% | 30.6% |
| tools/search | 22.2% | 11.1% |
| tracing/instrument | 20.4% | 0.0% |
| tracing/two-services | 20.4% | 29.6% |

</details>

**How the runs ended.** With the skill the six replies were used up 43 times, without it 24 times. Two more runs without it ended because the conversation was full.

| 20 short requests, how the runs ended | runs with the skill | runs without it | requirements met that the request does not name, with | without |
|---|---:|---:|---:|---:|
| the agent said that it was done | 137 | 154 | 41.4% | 30.8% |
| its replies were used up | 43 | 24 | 22.6% | 29.3% |
| its conversation was full before that | 0 | 2 | - | 8.3% |
| no requirement met at all, in either case | 20 | 14 | 0.0% | 0.0% |
| its files import a package of brillQ, in either case | 22 | 0 | 46.3% | - |

## Limits

- **The same authors wrote the skills, the tasks and the checks.** They knew the thirty tasks when they improved the skills on the ten for trying out. So the tasks are open to everybody: `python validation/agents.py show approvals/pay-once` prints what an agent is told. And what a short request should not have to say is what these authors hold to be necessary.
- **A check can be wrong.** Those of the short requests were read again beside the work of the agents, and fifteen were corrected. Those of the thirty tasks were not read again in this way. And a check that something does not happen is also met by a program that does nothing. All of this is the same for both groups.
- **These models are small,** and their weights are compressed. How much a skill helps a large model is not measured.
- **The skill was always loaded** in one group. An agent that has to pick it first picks another one at times, or none.
- **Six replies are few, and so are 10,000 tokens.** In 225 of the 540 runs on long tasks and in 69 of the 360 on short requests the agent was stopped before it said that it was done: 157 and 67 times because its six replies were used up, 68 times and twice because its conversation was full. With more room both groups would meet more, and the difference could be another one.
- **The tasks are small programs.** A project with many files is another matter.

## Repeat it

```bash
pip install -e . -r validation/agents-requirements.txt
python validation/agents.py ask --model gemma-4-e4b --out runs                  # hours: an open model does the tasks on this machine
python validation/agents.py ask --model gemma-4-e4b --short --out runs/short    # and the short requests
python validation/agents.py collect runs --into mine                            # the folder mine has to be there
python validation/effect.py mine
```

`--address` takes a model of a provider instead. What every agent wrote and saw is on the branch [`runs`](https://github.com/brillQ-today/brillq-playbook/tree/runs). If you find a check wrong, correct it and run `python validation/agents.py judge runs`. It tries the stored files of both groups again, and no model has to work for that.
