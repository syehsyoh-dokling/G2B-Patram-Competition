# Accuracy log, set `third`

40 of 40 trucks, each from the picture of the truck to the answer of the bank. Made by `python suite/flow_test.py --log third`.

| What | Right |
|---|---|
| **The purchase ended as it should** (paid to the right account with the right amount, or stopped at the right step) | **40 of 40 = 100.0%** |
| Purchases with a problem that were paid | 0 of 18 |
| Valid purchases paid rightly | 22 of 22 = 100.0% |
| of these paid automatically | 18 of 22 = 81.8% |
| of these without a person at any step | 8 of 22 = 36.4% |
| Purchases stopped because the price had changed without a memo, then confirmed by a person | 5 of 26 |
| Number plate read (without the plates under mud) | 36 of 36 = 100.0% |
| Values read at Gate | 834 of 837 = 99.6% |
| Values read at Check | 448 of 448 = 100.0% |
| Values read at Books | 312 of 312 = 100.0% |
| Bank details read at Pay | 50 of 50 = 100.0% |
| First decision of Gate, before a person | 39 of 40 = 97.5% |
| First decision of Check | 24 of 25 = 96.0% |
| First decision of Pay | 22 of 22 = 100.0% |

The person was played by the test program, which types what is really printed. It says nothing about the mistakes of real people.

## Answers of the banks

| Bank | Last status | Payments |
|---|---|---|
| Airwallex sandbox | PAID | 9 |
| Sandbox bank | PAID | 13 |

`bank.json` holds every answer word for word. The Airwallex sandbox is run by Airwallex; the "Sandbox bank" is our own stand-in.

## Wrong values that were taken as sure

- third_32 trucks e2.bill_number: read 47233170493, printed 472331705493
- third_33 trucks e2.bill_number: read 849032759004, printed 849032759904
- third_33 trucks e3.vehicle_number: read WB37CE3466, printed WB37CE3966

## Decisions and ends that differ from the plan

- third_06 (valid, truck moved): invoices said REVIEW, expected APPROVE. Not settled after reading again: invoice_number.
- third_33 (value altered, truck tilt): trucks said HOLD, expected PERSON. The truck at the gate is the one on the papers

## The transport of the same trucks

Asked for on every trip, also where it must be refused.

| What | Right |
|---|---|
| **Paid with the right amount to the right account, or not paid** | **40 of 40 = 100.0%** |
| Transports paid that must not be paid | 0 of 22 |
| Transports that are due, paid rightly | 18 of 18 = 100.0% |
| of these with a value typed by a person | 1 |
| Values read on the lorry receipt | 199 of 199 = 100.0% |

| Case | Must be | Result | Trucks |
|---|---|---|---|
| asks for more | not paid | right | 3 |
| held at the gate | not paid | right | 12 |
| in order | paid | right | 17 |
| no agreed price | not paid | right | 2 |
| same papers again | not paid | right | 1 |
| same receipt | not paid | right | 1 |
| sender paid | not paid | right | 3 |
| weight covered | paid | right | 1 |

| Bank | Last status | Payments |
|---|---|---|
| Airwallex sandbox | PAID | 11 |
| Sandbox bank | PAID | 7 |

Pay, journal and report compared by the application at the end:

- fits: Goods: 22 payments, 2,399,459.55 rupees, the same in Pay, in the journal and in this report
- fits: Transport: 18 payments, 186,215.94 rupees, the same in Pay, in the journal and in this report

Wrong values that were taken as sure:

None.

Results that differ from the plan:

None.
