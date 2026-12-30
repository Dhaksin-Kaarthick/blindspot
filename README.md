# BlindSpot

**Your reconciliation agent says 98% matched. BlindSpot shows which mistakes it cannot see, before you sign the month.**

An agent that wrongly matches a payment reports it exactly like a correct one. So the person signing off has no way to know what was missed. BlindSpot hides known errors in a copy of the month, runs the agent on that copy without telling it, and maps what it catches. Then it checks the real month itself and says **Sign**, **Sign, with limits**, **Don't sign** or **Can't say**.

Built for the Razorpay AI Buildathon, Track 04 (AI Finance Controller). All data is synthetic.

## See it

**[Open BlindSpot](https://dhaksin-kaarthick.github.io/blindspot/)**, or run it yourself:

```bash
git clone https://github.com/Dhaksin-Kaarthick/blindspot.git
cd blindspot
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[web,dev]"   # macOS and Linux: .venv/bin/python
.venv/Scripts/python -m blindspot.cli serve
```

Open http://127.0.0.1:8321. It starts with saved results for three real agents, so you need no API key and no downloads. `blindspot export` writes the hosted copy to `site/`.

**Try to fool it.** On the [upload page](https://dhaksin-kaarthick.github.io/blindspot/try.html) or your own copy, download a made-up month, hide mistakes in it and drop the file back on the page. The page changes to show what our checks find in it, and the results page gets a "Your file" tab. Then enter your list to get a score. The file is checked on your computer and never sent anywhere: the hosted page has no server, so it runs the same Python code inside your browser with [Pyodide](https://pyodide.org). The first check there downloads about 6 MB. Agents can't be run on an uploaded file.

## What we found

We tested three public reconciliation agents written by other people. To protect them, we don't name them, the code that connects to them is not in this repository, and their messages are reworded on the page. That also means you can't re-run these three results yourself. You can run everything else, including the dummy agents with known blind spots.

| Error hidden (3 of each) | Agent A | Agent B | Agent C |
|---|---|---|---|
| Fee too high | sees it | can't be tested | sees it |
| Wrong GST on the fee | **blind** | **blind** | sees it |
| Bank credit missing | sees it | sees it | **blind** |
| Bank credit too small | sees it | sees it | sees it |
| Bank credited twice | sees it | sees it | sees it |
| Failed payment settled | sees it | **blind** | **blind** |
| Payment never settled | **blind** | sees it | sees it |
| Payment settled twice | **blind** | sees it | sees it |
| Refund taken twice | **blind** | sees it | sees it |
| Settled for less than paid | **blind** | sees it | sees it |
| **Caught** | **15 of 30** | **21 of 27** | **24 of 30** |

Each also got a month of 214 payments with 3 real errors in it. Each missed one of the three, and each month ends as **Don't sign**.

| | Agent A | Agent B | Agent C |
|---|---|---|---|
| Matched, as the agent claims | 90.2% | 98.6% | 97.7% |
| Matched, after our checks | 83.6% | 98.1% | 96.7% |
| Whole test took | 6 s | 3 s | 7 s |

The totals depend on which error types we chose. The useful result is *which* types each agent misses, and that they differ.

## How it works

1. Run the agent on the untouched month and remember what it flags.
2. Check our connection to the agent. If it fails any of four rules, the answer is "Can't say" and the agent is not blamed.
3. Hide 3 of each of 10 error types in copies of the month. No two share a settlement.
4. Run the agent on each copy. An error is caught if the agent raises anything new about that record, for any reason.
5. Run our own 16 checks on the real month: those 10 types, plus 6 we look for but never hide.
6. List our findings and everything the agent raised. Any open problem means "Don't sign" until a person writes down why it is settled. If something couldn't be checked, the best answer is "Sign, with limits".

More in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

**If our checks find these errors, why test the agent?** The checks cover 16 known types. The agent does the wider matching, and you will rely on it again next month. The test shows why an error got through, and that it will get through again.

## Where AI is used, and where it isn't

| Job | Who does it |
|---|---|
| Draft the connection to a new agent | Claude, then a person reads it, then code tests it |
| Work out which record an agent's free text means | Claude, but only ids that exist are accepted. **Written and tested, not used by any agent here yet.** |
| Hide errors, check, score, add up money, decide | Plain code |

The AI parts have tests with stand-in replies. They have **not yet been run against the live API**, and none of the results above use them.

## How far to trust it

- **It covers 16 error types, and tests the agent on 10 of them.** "Sign" means none of the 16 was found. It does not mean the books are clean.
- **It does not estimate how many errors are left.** We tried. It said 100 when the answer was 10.
- **Our checks scored 1,200 of 1,200 with no false alarms** on 40 months kept aside (seeds 2001 to 2040, run once). An earlier version scored the same on seeds 1001 to 1040, and a reviewer still found honest months it got wrong. So this score is weaker than it sounds: we wrote both the errors and the checks. Seeds 3001 to 3040, run once after we added five checks, gave the same score for the first ten types. So did seeds 4001 to 4040, after the sixteenth check.
- **An outside test found five gaps, now closed.** An AI assistant hid errors in a small month. We found 5 of 5 the first time. Then it read our code and picked five we did not look for: we found 0 of 5 and still said "Sign, with limits". We added a check for each, so finding them now proves little. Then the author of this project hid two mistakes through the upload page, and we found 1 of 2. We added a check for the missed one, a paid order marked "not-paid". A person from outside the project has not tried yet. See [docs/OUTSIDER_TEST.md](docs/OUTSIDER_TEST.md).
- **Still not covered:** bank credits that match no settlement when the bank text does not say Razorpay, or in the first days of the month (we list those as not checked), and any error type not on our list.
- **Three agents, all student projects, on made-up data.** We had read some of their code during an earlier trial.
- **Agents run in a separate process without your API keys. That is not a full security sandbox.** Read an agent's code before you run it.

## Commands

```bash
python -m blindspot.cli month --agent dummy_one_gap --seed 5 --real-errors 3 --out data/my_month.json
python -m blindspot.cli test --agent dummy_one_gap --month data/my_month.json
python -m blindspot.cli evaluate --seeds 1-20
python -m pytest
```

Three dummy agents are included: `dummy_silent` sees nothing, `dummy_noisy` flags everything, and `dummy_one_gap` misses one error type.

**To test your own agent,** put two files in a `private/` folder, which git ignores: `connector_<name>.py` and `driver_<name>.py`. `blindspot/connectors/external.py` shows what they need. `scripts/setup_agents.py` can download an agent at a fixed version with its own environment.

To have Claude draft those two files, install the `ai` extra, sign in and allow recording:

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
BLINDSPOT_RECORD=1 python -m blindspot.cli draft-connector --name agent_d --readme path/README.md --sample path/input.csv
```

## Prior work

[ControlChaos](https://github.com/akkiyolo/controlchaos) already applies mutation testing to finance: it plants errors in synthetic ledgers and scores its own 15 built-in controls. BlindSpot differs in testing agents written by other people, checking the connection before blaming them, and ending in a sign-off decision.
