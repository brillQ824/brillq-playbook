---
name: brillq-agent-approvals
description: Puts the actions of an agent under rules in code. Sorts tools into allowed, approved by a person and forbidden, shows approvers the exact arguments, makes every action run exactly once even after retries and crashes, enforces spending and count limits per period, and keeps a tamper-evident history, using brillq-ledger. Use when an agent can pay, send, order, delete, publish or change records, or when someone proposes letting the agent ask for confirmation in the chat.
license: Apache-2.0
compatibility: The code uses brillq-ledger (pip install git+https://github.com/brillQ-today/brillq-ledger), a single SQLite file, Python 3.10 or newer.
metadata:
  author: brillQ
  version: "0.1.0"
---

# Approvals, exactly-once actions and limits

A prompt that says "ask before paying" is a request, not a control: the model can skip it, be talked out of it by injected text, or change the arguments after the person said yes. The decision has to sit in code around the tool, and it has to be about the exact call that will run.

## Workflow

Work through the steps when you build a whole system. For a single function or a fix, take only the parts that apply to it, and write no documents that nobody asked for.

- [ ] 1. Classify every action
- [ ] 2. Write the policy as data
- [ ] 3. Wrap the tools
- [ ] 4. Give approvers what they need
- [ ] 5. Handle unknown outcomes
- [ ] 6. Check the history

### 1. Classify every action

For each tool, decide one of four:

| Class | Examples | Rule |
|---|---|---|
| Read | search, read a record | allow |
| Reversible, small | draft an email, add a tag | allow, with a count limit per day |
| External, costly or irreversible | pay, send to a customer, delete, publish, order | approval above a threshold, period budget below it |
| Never | pay to a new account above a large amount, mass deletion | deny |

Base thresholds on the damage a wrong call does, not on how often the agent is right.

### 2. Write the policy as data

```python
from brillq_ledger import Budget, Ledger, Policy, Rule

policy = Policy(
    rules=[
        Rule("deny", action="pay", min_amount=10_000),
        Rule("allow", action="pay", max_amount=100),
        Rule("approve", action="pay"),
        Rule("allow", action="search_*"),
    ],
    budgets=[
        Budget(limit=1_000, currency="EUR", action="pay", period="day"),
        Budget(max_count=20, action="send_email", period="day", on_exceed="approve"),
    ],
)
ledger = Ledger("ledger.db", policy)
```

The first matching rule decides. A budget covers a day, a week, a month or the total; its day begins at midnight UTC or in the `timezone` you name. It adds up what ran in the period and everything that is still open: approved, running, or with an unknown outcome. An action that would exceed it is refused, or goes to a person with `on_exceed="approve"`.

### 3. Wrap the tools

```python
from brillq_ledger import ActionRejected, ApprovalRequired, InDoubt, KeyConflict

@ledger.guard("pay", agent="buyer", amount="amount", currency="EUR", key="invoice", must_match=("supplier", "amount"))
def _pay(invoice: str, supplier: str, amount: float) -> dict:
    return bank.transfer(supplier, amount)           # the action and nothing else: no test of the amount, no question

def pay(invoice: str, supplier: str, amount: float) -> dict:
    """The tool of the agent. It answers with what the ledger has decided."""
    try:
        return {"status": "paid", "result": _pay(invoice, supplier, amount)}
    except ApprovalRequired as wait:                 # a person has to decide
        return {"status": "waiting", "id": wait.action.id}
    except ActionRejected as no:                     # a rule or a person said no
        return {"status": "refused", "why": str(no)}
    except InDoubt as lost:                          # no answer came back: nobody knows whether it was paid (step 5)
        return {"status": "unknown", "id": lost.action.id, "why": str(lost)}
    except KeyConflict as other:                     # the invoice is known with another supplier or amount
        raise ValueError(str(other)) from other      # or an answer, whatever the callers of this function expect

def approve(action_id: str, person: str) -> dict:
    """For a page or a chat button, never a tool of the agent."""
    action = ledger.approve(action_id, by=person)    # only records the yes; raises InvalidState when nothing waits
    return {"status": "paid", "result": _pay(**action.args)}         # the same call again: this is what pays, once
```

The name in `guard("pay")` is the one that the rules use; without it, the name of the function counts. The ledger decides before the guarded function starts. An allowed call runs once and its result is recorded; the same call again, also after a restart, returns the recorded result instead of paying again. That is what makes it "once per invoice", and it needs no budget.

- `amount` and `currency` say what the rules and budgets look at: the name of an argument, or a currency as such. `Rule("allow", max_amount=100)` never fits a call that names no amount, and everything would wait for a person.
- `key` names the argument that says what the action is about. Without it every argument counts: once an invoice is paid, the same one with another date is paid again, and two equal payments without a number count as one. Parts of one invoice need their number in the key: `key=lambda v: (v["invoice"], v["part"])`. Where a tool has nothing to take a key from, `Policy(..., hold_repeats_within=3600)` makes a request wait for a person when one like it was done in the hour before.
- `must_match` names what has to stay the same. Another amount for a known invoice raises `KeyConflict` instead of returning the old result. It is an exception of the ledger, no `ValueError`, so catch it by its name.
- `ledger.pending()` lists the actions that wait, each with `id` and `args`, and `ledger.reject(action_id, by="anna", reason="duplicate invoice")` is the other answer.
- Without the function `pay`, a call that waits raises `ApprovalRequired` with a message that the agent can pass on. Tell the agent in its instructions to report that the action is waiting and to continue with other work, not to retry or rephrase it.

An approved action also runs when the agent calls the tool again with the same arguments, or from a worker:

```python
ledger.drain({"pay": lambda action: bank.transfer(action.args["supplier"], action.args["amount"])})
```

### 4. Give approvers what they need

```bash
brillq-ledger --db ledger.db pending
brillq-ledger --db ledger.db show <id>
brillq-ledger --db ledger.db approve <id> --by anna --note "known supplier"
brillq-ledger --db ledger.db reject <id> --by anna --reason "duplicate invoice"
```

Show the approver the stored arguments (recipient, amount, account, text to be sent), the agent's stated reason next to them, the budget left, and whether the action can be undone. Never show only the model's summary of the action. Approval checks the budgets again at that moment; `--override-budget` makes an exception and records it. Pending actions expire after a set time (24 hours by default), so an old approval cannot fire days later in a different situation.

### 5. Handle unknown outcomes

A connection can break after the bank has paid. So an exception says nothing about the money, and neither does a crash or a timeout: the action becomes `unknown`, the call raises `InDoubt`, the amount stays reserved, and the same call never runs again on its own. When an exception means that nothing has happened, say so with `no_effect`:

```python
@ledger.guard("pay", agent="buyer", amount="amount", currency="EUR", key="invoice", must_match=("supplier", "amount"), no_effect=bank.Declined)
def _pay(invoice: str, supplier: str, amount: float) -> dict:
    return bank.transfer(supplier, amount, idempotency_key=ledger.running.key)
```

After such an exception the action has `failed`. The exception comes through to the caller, and the amount is free again. The same call then raises `InvalidState` with the reason, or runs again when the guard says `retry_failed=True`. Never name a timeout or a broken connection in `no_effect`; the tool can also raise `NoEffect("the bank is closed")` itself.

When the service recognises a key that comes again, hand over `ledger.running.key` and set `idempotent=True`; then a repeated call is safe. Otherwise a person checks and records the truth:

```bash
brillq-ledger --db ledger.db recover
brillq-ledger --db ledger.db resolve <id> --outcome succeeded --by anna --note "seen on the statement"
```

### 6. Check the history

```bash
brillq-ledger --db ledger.db verify
brillq-ledger --db ledger.db export > history.jsonl
```

`verify` recomputes the hash chain of events, so edits, deletions and reordering inside it are detected. A history that was cut off at its end or computed again as a whole can look intact to `verify`. So keep the line that it prints in a place that nobody who writes to the ledger can reach, and look later whether the event with that number still has a hash that begins with that head (`brillq-ledger --db ledger.db export | sed -n 42p` prints event 42). Export the history regularly to a place the agent cannot write to.

Test it before it guards real money: the same call twice runs once, another amount is refused, a call above the limit does not run, and after a timeout the same call does not reach the bank again. `Ledger(path, policy, clock=...)` takes a function that returns the seconds since 1970, so a test can move to the next day.

## Gotchas

- A per-action limit alone invites splitting: ten payments of 99 instead of one of 990. Always add a period budget for the same action.
- Approving in the chat ("yes, go ahead") approves the model's description, not the call. The model may then call with other arguments. Approve stored actions by id.
- Approvers who approve almost everything within seconds have stopped checking. Measure it with test items: now and then a flawed copy of a real action that can never run joins the queue, and the share rejected shows whether anyone checks. Reduce the volume that reaches them by raising automatic limits where history shows no problems.
- Retrying a timed-out payment without an idempotency key pays twice. Treat timeouts as unknown, never as failed.
- The agent's identity in rules must come from your code, not from the model's output; otherwise an injected instruction can claim to be another agent.
- Keep the ledger file out of reach of the agent's own tools (no file write access to it).
