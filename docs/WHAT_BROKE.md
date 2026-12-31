# What broke, and what we did about it

**1. The first idea was already built.** We pitched an agent that finds customers repaid twice, and called it unique after a shallow search. A deeper search, reading READMEs instead of titles, found an entry doing the same thing. We dropped it, then ruled out two more ideas the same way before this one.

**2. A headline feature failed its own trial.** BlindSpot was going to estimate how many real errors were left. In a trial it said 100 when the answer was 10, and 10 when it was 100. Agents catch either all or none of an error type, so there is nothing to extrapolate from. We removed the feature and say so.

**3. A working agent looked completely broken.** Agent C matched nothing. We blamed the pandas version, rebuilt the environment, and were wrong. Its own generator and matcher use different names for one field. We were one step from publishing an unfair result. That is why the gate exists: no result is shown until the connection reproduces what the agent is known to do.

**4. The gate then caught us.** On a full run it refused Agent A. One hidden refund error could not be expressed in that agent's files, because they hold no refund list. The fault was in our planting code, not the agent. We fixed it and added a test across 40 months.

**5. Normal months ran out of hiding places.** Once a settlement had held one bank error, our code never used it again, so some months got 28 errors instead of 30. One seed had passed by luck. The test now covers 40 seeds.

**6. A reviewer made it say "Sign" when it shouldn't.** With all 176 tests passing, an independent review found two serious faults. If an agent warned about one payment and we found a problem with another in the same settlement, the agent's warning vanished. And if we misread the agent's ids, we reported the agent as blind. Our gate tested the files we wrote but never how we read the answer. We reproduced each serious finding in the code with a test before fixing it, and added a fourth gate rule. The three agents' results did not change.

**7. The author fooled it on the first try.** We found 1 of 2 mistakes hidden through the upload page. The other was a paid order whose status was changed to "not-paid", so the customer could have been asked to pay twice. No check looked for that. We wrote a failing test from the same file, then added the sixteenth check. It stays quiet when an order is only part paid or the money was given back. On 40 new months it raised no false alarms.
