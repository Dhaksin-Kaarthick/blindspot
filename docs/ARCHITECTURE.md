# Architecture

```
 month.json ──► clean run ──► gate ──► hide errors ──► blind runs ──► map
     │         (agent alone)   │        (in copies)                    │
     │                         └─ fails: CAN'T SAY                     ▼
     └──────────────► our 15 checks on the real month ──► open items ──► decision
```

| Part | Job |
|---|---|
| `month.py` | One standard form for a month. Money is whole paise. |
| `generate.py` | Synthetic months, plus five honest cases that look like errors |
| `catalogue.py` | 10 error types we can find and hide, and 5 we only look for in the real month |
| `planting.py` | Picks where to hide errors so none can be mistaken for another |
| `connectors/`, `drivers/` | A thin layer per agent. The driver runs inside the agent's own environment. Connections to real agents live in `private/`, which is not published. |
| `runner.py` | Separate process, time limit, no API keys. Agent faults come back as results, never as crashes. |
| `gate.py` | The first three rules a connection must pass. The fourth is checked while scoring. |
| `scorer.py` | Turns blind runs into the map |
| `signoff.py` | Open items, match rates, fixed decision rules |
| `upload.py` | Reads a hand-edited month with clear error messages, runs our checks on it, and scores them against the person's own list. No agent runs and nothing is saved. |
| `web/` | Three pages: `index.html` (landing, animated with GSAP), `results.html` and `try.html` (upload and score). The last two share `base.js`, and all three share `base.css`. The server listens on this computer only. |
| `ai.py` | Drafting connections and reading free text. Answers are saved and replayed. Not used by the three agents here, and not yet run live. |

## The gate

1. **Nothing lost.** Hide errors, convert the month to the agent's files, rebuild it from those files alone, and find the same errors again. This proves the evidence was in the files the agent was given.
2. **Known results reproduced.** On its own sample data, the agent must give the numbers it is known to give.
3. **Not flagging everything.** Over half the payments flagged on an untouched month means something is wrong with the connection.
4. **Answers understood.** Everything the agent flags must trace back to a record, and its new flags must mostly land on what we hid. Otherwise we are misreading it.

## Choices worth knowing

- **Any new flag counts as a catch,** whatever its reason. This favours the agent.
- **Nothing the agent raises is dropped.** It is joined to our finding on the same record, with its words shown, or it stays open on its own.
- **If an agent stops,** each error is run again alone, so one crash cannot hide the other results.
- **Amounts for hidden errors are worked out from the change made,** not by asking our own checks.
- **A score pairs each listed mistake with one finding on the same record.** It can't tell if the reason is right, so the person can correct it.
- **Text from an agent is never treated as page markup.** It is only ever inserted as plain text.
