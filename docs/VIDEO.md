# Five-minute video

This was the first plan. The finished video runs 1:57, and its script and scenes are in [video/](../video/README.md).

| Time | Show | Say |
|---|---|---|
| 0:00 | An agent's answer, reworded: "The amounts agree exactly. Confidence 1.00." | "This agent is certain. It is also wrong: the GST on this fee is 28%, not 18%." |
| 0:25 | Agent A's page, "Don't sign" | "A finance head has to sign this month. The agent claims 90% matched. After our checks it is 84%. The gap is what nobody told them." |
| 1:00 | Terminal: `blindspot test --agent dummy_one_gap` | "We hide 30 errors in copies of the month. The agent isn't told." |
| 1:30 | The blind-spot chart; pick "Payment settled twice" under Agent A | "White dots are caught, pink outlines are missed. Here is what we hid, and here is what it said." |
| 2:10 | The comparison table | "Three agents, three different blind spots. None of them warned anyone." |
| 2:45 | The four gate rules | "Before we blame an agent, we test ourselves. This gate refused our own code once." |
| 3:20 | Resolve an item with a blank reason, then a real one | "No reason, no sign-off." |
| 3:50 | "Where AI is used" table | "AI drafts connections. It never touches the money or the decision." |
| 4:20 | WHAT_BROKE.md | "We planned to estimate how many errors remain. It said 100 when the answer was 10, so we removed it." |
| 4:45 | "Don't sign" | "It covers sixteen error types. It doesn't promise clean books. It tells you where not to trust the machine." |

Don't show agent names, `agents.local.json`, or the `agents` and `private` folders on screen.
