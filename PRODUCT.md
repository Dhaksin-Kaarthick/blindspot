# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

A finance head or controller at an Indian business that takes payments through Razorpay, on the day they must sign off a month that an AI agent reconciled. Second audience: judges of the Razorpay AI Buildathon, Track 04 (AI Finance Controller), who have a few minutes.

## Product Purpose

BlindSpot finds the errors a reconciliation agent can't see, before someone signs. It ends in one of four answers: Sign; Sign, with limits; Don't sign; Can't say.

## Positioning

It hides known errors in a copy of the real month, runs someone else's agent without telling it, and maps what the agent missed. It tests the agent; it does not replace it.

## Capabilities and Constraints

- Agents are tested on 10 error types. The month itself is checked for 15.
- Fixed rules decide. No AI is used in any result.
- Visitors can hide mistakes in a sample month, upload it and score the checks. Agents can't run on an uploaded file.
- All data is synthetic. The three tested agents are open-source projects shown without names; never name them.
- No paid services.

## Evidence on Hand

- Saved results in `data/sample_results/`: Agent A caught 15 of 30 hidden errors, B 21 of 27, C 24 of 30.
- Agent A said 90.2% of 214 payments matched. After our checks it is 83.6%.
- None: customers, testimonials, press, logos. Do not invent them.

## Product Principles

- Show the test, don't claim the result.
- Say what was not checked.
- Plain words that someone outside finance can follow.

## Accessibility & Inclusion

Works by keyboard, at phone width, and with reduced motion.
