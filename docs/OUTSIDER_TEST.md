# Test our checks with errors we didn't choose

Our own score only covers mistakes we thought of. This test needs someone else. **Done by an AI assistant, see the results below. Also done by the author. Not yet done by a person from outside the project.**

**The easy way:** open https://dhaksin-kaarthick.github.io/blindspot/try.html, or run `python -m blindspot.cli serve` and open http://127.0.0.1:8321/try.html. It gives you the file, checks your copy, then scores it against your list. Write the score down, because it isn't saved.

The steps below do the same by hand.

**For the person hiding errors**

1. Make a month: `python -m blindspot.cli month --agent dummy_silent --real-errors 0 --seed 77 --out data/outsider.json`
2. Open `data/outsider.json`. It has orders, payments, refunds, settlements, settlement lines and bank lines. Amounts are in paise.
3. Hide 5 to 10 mistakes a real month could contain. They don't have to be on our list.
4. Write down what you changed. Don't show it to anyone yet.

**For us**

1. Run `python -m blindspot.cli test --agent dummy_silent --month data/outsider.json`. The items listed are what our checks found.
2. Compare with the list. Publish what we missed in the README, whatever the number is.

## Results so far

An AI assistant hid the errors in rounds 1 and 2, and the author hid those in round 3. The month had 30 payments.

| Round | How the errors were chosen | Found at the time | Found now |
|---|---|---|---|
| 1 | Before reading our code | 5 of 5 | 5 of 5 |
| 2 | After reading our code, to get past it | **0 of 5** | 5 of 5 |
| 3 | By the author of this project, through the upload page | **1 of 2** | 2 of 2 |

All five in round 1 were types we already checked. Round 2 hid these, and we said "Sign, with limits":

- A customer charged twice for one order
- A Razorpay bank credit that no settlement explains
- An order marked paid although its payment failed
- An order paid for less than its amount
- A payment settled for more than the customer paid

Round 3 got past us with a paid order whose status was changed to "not-paid". The customer could have been asked to pay twice.

We then added a check for each. "Found now" is not evidence that we would find other new errors, because the checks were written with these in hand.
