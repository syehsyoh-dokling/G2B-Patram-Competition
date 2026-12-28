# Accuracy log, set `dev3`

9 of 9 trucks, each from the picture of the truck to the answer of the bank. Made by `python suite/flow_test.py --log dev3`.

| What | Right |
|---|---|
| **The purchase ended as it should** (paid to the right account with the right amount, or stopped at the right step) | **9 of 9 = 100.0%** |
| Purchases with a problem that were paid | 0 of 2 |
| Valid purchases paid rightly | 7 of 7 = 100.0% |
| of these paid automatically | 6 of 7 = 85.7% |
| of these without a person at any step | 5 of 7 = 71.4% |
| Purchases stopped because the price had changed without a memo, then confirmed by a person | 1 of 8 |
| Number plate read (without the plates under mud) | 9 of 9 = 100.0% |
| Values read at Gate | 189 of 189 = 100.0% |
| Values read at Check | 128 of 128 = 100.0% |
| Values read at Books | 96 of 96 = 100.0% |
| Bank details read at Pay | 14 of 14 = 100.0% |
| First decision of Gate, before a person | 9 of 9 = 100.0% |
| First decision of Check | 8 of 8 = 100.0% |
| First decision of Pay | 7 of 7 = 100.0% |

The person was played by the test program, which types what is really printed. It says nothing about the mistakes of real people.

## Answers of the banks

| Bank | Last status | Payments |
|---|---|---|
| Airwallex sandbox | PAID | 3 |
| Sandbox bank | PAID | 4 |

`bank.json` holds every answer word for word. The Airwallex sandbox is run by Airwallex; the "Sandbox bank" is our own stand-in.

## Wrong values that were taken as sure

None.

## Decisions and ends that differ from the plan

None.

## The transport of the same trucks

Asked for on every trip, also where it must be refused.

| What | Right |
|---|---|
| **Paid with the right amount to the right account, or not paid** | **9 of 9 = 100.0%** |
| Transports paid that must not be paid | 0 of 6 |
| Transports that are due, paid rightly | 3 of 3 = 100.0% |
| of these with a value typed by a person | 1 |
| Values read on the lorry receipt | 44 of 44 = 100.0% |

| Case | Must be | Result | Trucks |
|---|---|---|---|
| asks for more | not paid | right | 1 |
| held at the gate | not paid | right | 1 |
| in order | paid | right | 2 |
| no agreed price | not paid | right | 1 |
| same papers again | not paid | right | 1 |
| same receipt | not paid | right | 1 |
| sender paid | not paid | right | 1 |
| weight covered | paid | right | 1 |

| Bank | Last status | Payments |
|---|---|---|
| Airwallex sandbox | PAID | 2 |
| Sandbox bank | PAID | 1 |

Pay, journal and report compared by the application at the end:

- fits: Goods: 7 payments, 679,634.71 rupees, the same in Pay, in the journal and in this report
- fits: Transport: 3 payments, 54,388.28 rupees, the same in Pay, in the journal and in this report

Wrong values that were taken as sure:

None.

Results that differ from the plan:

None.
