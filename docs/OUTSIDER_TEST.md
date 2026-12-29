# Test our checks with errors we didn't choose

Our own score only covers mistakes we thought of. This test needs someone else. **Not done yet.**

**For the person hiding errors**

1. Make a month: `python -m blindspot.cli month --agent dummy_silent --real-errors 0 --seed 77 --out data/outsider.json`
2. Open `data/outsider.json`. It has orders, payments, refunds, settlements, settlement lines and bank lines. Amounts are in paise.
3. Hide 5 to 10 mistakes a real month could contain. They don't have to be on our list of ten.
4. Write down what you changed. Don't show it to anyone yet.

**For us**

1. Run `python -m blindspot.cli test --agent dummy_silent --month data/outsider.json`. The items listed are what our checks found.
2. Compare with the list. Publish what we missed in the README, whatever the number is.
