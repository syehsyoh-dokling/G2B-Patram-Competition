# Accuracy log, set `second`

40 of 40 trucks, each from the picture of the truck to the answer of the bank. Made by `python suite/flow_test.py --log second`.

| What | Right |
|---|---|
| **The purchase ended as it should** (paid to the right account with the right amount, or stopped at the right step) | **40 of 40 = 100.0%** |
| Purchases with a problem that were paid | 0 of 18 |
| Valid purchases paid rightly | 22 of 22 = 100.0% |
| of these paid automatically | 18 of 22 = 81.8% |
| of these without a person at any step | 11 of 22 = 50.0% |
| Purchases stopped because the price had changed without a memo, then confirmed by a person | 2 of 26 |
| Number plate read (without the plates under mud) | 36 of 36 = 100.0% |
| Values read at Gate | 836 of 838 = 99.8% |
| Values read at Check | 448 of 448 = 100.0% |
| Values read at Books | 312 of 312 = 100.0% |
| Bank details read at Pay | 49 of 50 = 98.0% |
| First decision of Gate, before a person | 39 of 40 = 97.5% |
| First decision of Check | 25 of 25 = 100.0% |
| First decision of Pay | 22 of 22 = 100.0% |

The person was played by the test program, which types what is really printed. It says nothing about the mistakes of real people.

## Answers of the banks

| Bank | Last status | Payments |
|---|---|---|
| Airwallex sandbox | PAID | 9 |
| Sandbox bank | PAID | 13 |

`bank.json` holds every answer word for word. The Airwallex sandbox is run by Airwallex; the "Sandbox bank" is our own stand-in.

## Wrong values that were taken as sure

- second_04 payments ifsc: read SYNB0060668, printed SYNB0600668
- second_32 trucks e2.buyer_gstin: read 07ZZZX3854F7ZC, printed 07ZZZCX3854F7ZC
- second_33 trucks e3.vehicle_number: read KL22DB3211, printed KL22DB3214

## Decisions and ends that differ from the plan

- second_33 (value altered, truck tilt): trucks said HOLD, expected PERSON. The truck at the gate is the one on the papers
