# BlindSpot: design

Status: **approved 2026-12-29**. No product code exists yet. `spike/` is throwaway.

**Changed while building:** the connector gate has a fourth rule (every agent flag must trace to a record). Anything our checks could not look at gives SIGN, WITH LIMITS. Our own findings are shown even when the agent cannot be judged. The connections to Agents A, B and C are kept out of the public repository, and their messages are reworded. An agent's exception is joined to ours only when both are about the same record.

## 1. What it is

BlindSpot tests a reconciliation agent before a finance head trusts it. It hides known errors in a copy of the month's records, runs the agent on that copy, and shows which error types the agent cannot see. It then checks the **real** month itself, points out what the agent missed, and recommends "sign" or "don't sign".

**Who it's for:** the person who signs off the month at a merchant whose books are matched by software.

**Why it matters:** an agent that says "98% matched" gives no sign of what it missed. In our trial, three public Track 04 projects all missed some planted errors silently, and each missed different ones.

| Trial (30 planted errors each) | Flagged | Halted | Silently missed |
|---|---|---|---|
| Agent A | 15 | 0 | 15 |
| Agent B | 21 | 0 | 9 |
| Agent C | 21 | 3 | 6 |

## 2. Goals and limits

**Goals**
- Close one finance task: the month-end sign-off, on a batch of 200+ payments.
- Report the numbers Track 04 asks for: match rate, measured accuracy, speed, and an honest list of exceptions.
- Test agents we did not write, without changing their code.
- Run the whole demo without an API key.

**Not in this version**
- Estimating how many real errors remain. The trial showed this does not work.
- Fixing the agent, moving money, or posting to any ledger.
- Live Razorpay account access, logins, multiple users, or a public ranking of projects.

**It has failed if**
- it tells someone to sign when a planted or real error it knows how to check is still open;
- it blames an agent for a mistake in our own connection to it;
- it reads as "we embarrassed other students".

## 3. Approaches considered

| Approach | Good | Bad |
|---|---|---|
| **A. Standalone tester that connects to any agent (chosen)** | Tests other people's agents; clear demo; fits month-end sign-off | Each agent needs a connection |
| B. Test library developers add to their own project | Simple to build | The author still grades their own work, which is the problem we found |
| C. Public leaderboard of finance agents | Eye-catching | Names and shames; not a finance task |

A is chosen because independence is the whole point, and because it is the main difference from ControlChaos, which tests its own built-in controls. ControlChaos will be credited in the README.

## 4. How it works

```
 real month ──► 1. clean run ──► 2. hide errors ──► 3. agent runs ──► 4. score
 (5 files)      (agent alone)    (in a copy)        (blind)           │
     │                                                                ▼
     │                                                      5. blind-spot map
     │                                                                │
     └──────────► 6. check the REAL month for all 10 types    ◄───────┘
                                      │
                                      ▼
                     7. exceptions + SIGN / DON'T SIGN
```

1. **Clean run.** The agent runs on the untouched month. What it flags here is remembered, so it is never counted as catching a planted error.
2. **Hide errors.** 30 errors: 10 types, 3 of each, each on a record the clean run did not flag.
3. **Blind run.** The agent receives only its normal input files. No labels, and no telltale IDs such as `900001` (the trial used these; the product must not).
4. **Score.** Each planted error gets one result:
   - **Caught:** a new exception names the affected record. Any reason counts, which favours the agent.
   - **Halted:** the agent stopped with an error.
   - **Missed:** nothing was reported.
   - **Not testable:** the files lack what is needed to spot it, such as an agreed fee rate.
5. **Blind-spot map.** A type is *seen* (3 of 3 caught), *partly seen*, *blind* (0 caught), *halts*, or *not testable*.
6. **Check the real month.** BlindSpot's own checks for all 10 types run on the real records. Types the agent is blind to are listed first. Catching 3 of 3 is thin evidence, so "seen" types are checked too.
7. **Decide.** Section 7.

## 5. Parts

Each part has one job and can be tested alone.

| Part | Job |
|---|---|
| `month` | One standard form for a month: orders, payments, refunds, settlements, bank lines. Whole paise only, no decimals. Loads and saves files. |
| `catalogue` | The error types. Each has `plant()` (hide one), `check()` (find it in any month), and a plain-English explanation. |
| `lookalikes` | Legitimate cases that resemble errors, to measure false alarms. |
| `connectors` | One per agent: write the month in its format, run it, and read its answer back as a list of flagged record IDs. |
| `runner` | Runs an agent in a separate process and temporary folder, with a time limit and no API keys passed in. |
| `scorer` | Turns results into the map. |
| `signoff` | Applies the decision rules. |
| `report` | The web page and a JSON file with every result. |

**Running errors together or alone.** Planted errors share as few runs as possible, but never two in the same settlement, so one catch cannot be credited to another error. If the agent halts, each error is rerun alone so one crash cannot hide other results. The trial needed exactly this.

### Error types

| # | Error | What the check compares |
|---|---|---|
| 1 | Fee too high | Fee against the agreed rate |
| 2 | Wrong GST on the fee | GST against 18% of the fee |
| 3 | Bank credit missing | Settlement with no bank line after the waiting period |
| 4 | Bank credit too small | Bank line against the settlement total |
| 5 | Bank credited twice | Two bank lines for one settlement |
| 6 | Failed payment settled | Payment status against settlement |
| 7 | Payment never settled | Captured payment in no settlement after the waiting period |
| 8 | Payment settled twice | One payment in two settlements |
| 9 | Refund taken twice | Refunds deducted against the merchant's refund list, and against the payment |
| 10 | Settled for less than paid | Settled gross against the captured amount |

**Look-alikes that must not be flagged:** two genuine partial refunds; a recent settlement still on its way; a settlement on hold; a difference of one rupee or less; two customers paying the same amount on the same day.

## 6. Connecting an agent, and where AI is used

In the trial, connecting to each agent took most of the effort, and one wrong field name made a working agent look broken. So AI helps here, and code decides whether to trust it.

| Job | Who does it |
|---|---|
| Draft a connector from the agent's README and sample files | AI |
| Decide whether the connector is good enough to use | Code (the gate below) |
| Read a free-text exception and say which record it means | AI, and only IDs that exist in the month are accepted |
| Plant errors, check, score, add up money, decide sign-off | Code only |

**The connector gate.** No result is shown for an agent until its connector passes all three:
1. Converting a month to the agent's format and back loses nothing the error types need.
2. On the agent's own sample data, it reproduces that agent's published or freshly measured results.
3. On a clean month, it does not flag nearly everything. More than half of records flagged means the connector is suspect.

A person reads and approves AI-drafted connector code before it runs. Approved connectors and recorded AI answers are saved in the project, so the demo needs no key.

## 7. The sign-off rule

Fixed rules, no AI, checked in this order:

| Result | When |
|---|---|
| **CAN'T SAY** | The connector gate failed, or the agent halts on the clean month |
| **DON'T SIGN** | The real month has any open exception, from the agent or from our checks |
| **SIGN, WITH LIMITS** | No open exceptions, but some type is not testable |
| **SIGN** | No open exceptions, and all 10 checks could run |

A person can mark an exception resolved with a written reason; the decision then recalculates. The page always states: *"This covers these 10 error types only."* A good result is not proof that the books are clean.

**Match rate** = payments followed cleanly from order to payment to settlement to bank, divided by all payments. It is shown twice: as the agent claims it, and after our checks.

## 8. What you see

One page, readable from top to bottom:

```
 August 2026 · 214 payments · Agent B
 ┌───────────────────────────────────────────────────┐
 │  DON'T SIGN                                       │
 │  Your agent found 0 problems. We found 3 it       │
 │  cannot see, worth ₹9,412.                        │
 └───────────────────────────────────────────────────┘

 What your agent can and can't see        planted  caught
 Bank credit missing         ● sees          3       3
 Payment settled twice       ● sees          3       3
 Failed payment settled      ○ BLIND         3       0
 Wrong GST on the fee        ○ BLIND         3       0
 Fee too high                – not testable: no agreed rate

 Check these before signing
 pay_K3x…  ₹4,850  Payment failed but was settled   [Resolve]
 pay_9Qm…  ₹4,520  Payment failed but was settled   [Resolve]
 pay_T7c…     ₹42  GST charged at 28%, not 18%      [Resolve]
```

Clicking a blind row shows one planted example next to the agent's own words about it, such as "the amounts agree exactly". (Figures above are illustrative.)

A second view compares Agents A, B and C side by side. This is the main demo moment.

## 9. Proving BlindSpot itself works

We must not repeat the mistake we found, which is grading ourselves only on cases we thought of.

- **Three dummy agents with known answers:** one flags nothing (must be blind to everything), one flags everything (must be stopped by gate rule 3 and end as CAN'T SAY), one has a single known gap (the map must show exactly that gap).
- **Held-out months:** checks are written against one set of synthetic months and scored once on a separate set, with both errors and look-alikes. Report precision, recall and rupees wrongly flagged.
- **An outsider's errors:** ask at least one other person to hide errors without telling us. Publish what we missed.
- **Repeat of the trial:** Agents A, B and C must give the same per-type pattern as the trial, or the difference must be explained.

**Targets:** no planted error of a known type missed by our own check; no look-alike flagged; under two minutes per agent. If a target is missed, the real number is published.

## 10. Ground rules

- Only synthetic data. The tool never touches real money or real accounts.
- Other people's projects are not copied into our repository. They are downloaded at a fixed version when needed. At least one has no licence file.
- They are called Agent A, B and C in the page, README and video. Contact the authors before naming any of them.
- Another person's code is read before it is first run, and runs without keys. A separate process is not a full security sandbox, and the README will say so.

## 11. Technical choices (my calls)

- **Python 3.12**, because all three test agents are Python and the trial code ran there.
- **FastAPI with one plain HTML page**, no front-end framework. A pre-run copy of the page is published as a static site so judges can open it without installing anything.
- **pytest** for tests.
- **Claude** for the two AI jobs, with the model name kept in settings.
- Each agent gets its own Python environment, because their package versions differ.

## 12. Build order

Each step leaves something that works.

1. Month format, 10 error types, checks, look-alikes, dummy agents.
2. Runner and scorer, giving a text blind-spot map for the dummy agents.
3. Hand-written connectors and gate for Agents A, B and C; repeat the trial.
4. Real-month check and sign-off rule.
5. The page.
6. AI-drafted connector, tried on a fourth project it has not seen.
7. Held-out scoring, outsider's errors, README, architecture diagram, 5-minute video.

If time runs short, drop step 6 first. Steps 1 to 5 are a complete entry, but without step 6 the only AI left is reading free-text exceptions, so the "AI judgment" score would be weaker.

## 13. The hard question a judge will ask

*"If your own checks find these errors, why test the agent at all? Just run the checks."*

Because each does a job the other can't:
- The checks cover 10 known types. The agent does the wider matching work, and the merchant will keep relying on it.
- Planting errors shows **why** a real error got through and that it will happen again next month, so the agent can be fixed or replaced.
- The same planted errors test our checks too. Nothing is trusted just because we wrote it.

If this answer doesn't convince you, the idea should change before we build.

## 14. For the "what broke" question

Real failures already recorded:
- The first idea was pitched as unique, but it had already been built. A deeper search caught it.
- The plan to estimate remaining errors failed its own test: it said 100 when the answer was 10.
- A working agent looked completely broken because of one field name. The first guess at the cause was wrong. This is why the connector gate exists.
