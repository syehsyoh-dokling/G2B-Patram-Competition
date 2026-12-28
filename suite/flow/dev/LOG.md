# Accuracy log, set `dev`

9 of 9 trucks, each from the picture of the truck to the answer of the bank. Made by `python suite/flow_test.py --log dev`.

| What | Right |
|---|---|
| **The purchase ended as it should** (paid to the right account with the right amount, or stopped at the right step) | **9 of 9 = 100.0%** |
| Purchases with a problem that were paid | 0 of 4 |
| Valid purchases paid rightly | 5 of 5 = 100.0% |
| of these paid automatically | 4 of 5 = 80.0% |
| of these without a person at any step | 1 of 5 = 20.0% |
| Purchases stopped because the price had changed without a memo, then confirmed by a person | 3 of 6 |
| Number plate read (without the plates under mud) | 8 of 8 = 100.0% |
| Values read at Gate | 187 of 187 = 100.0% |
| Values read at Check | 112 of 112 = 100.0% |
| Values read at Books | 72 of 72 = 100.0% |
| Bank details read at Pay | 12 of 12 = 100.0% |
| First decision of Gate, before a person | 9 of 9 = 100.0% |
| First decision of Check | 6 of 6 = 100.0% |
| First decision of Pay | 5 of 5 = 100.0% |

The person was played by the test program, which types what is really printed. It says nothing about the mistakes of real people.

## Answers of the banks

| Bank | Last status | Payments |
|---|---|---|
| Airwallex sandbox | PAID | 3 |
| Sandbox bank | PAID | 2 |

`bank.json` holds every answer word for word. The Airwallex sandbox is run by Airwallex; the "Sandbox bank" is our own stand-in.

## Wrong values that were taken as sure

None.

## Decisions and ends that differ from the plan

None.
