# Accuracy log, set `final`

40 of 40 trucks, each from the picture of the truck to the answer of the bank. Made by `python suite/flow_test.py --log final`.

| What | Right |
|---|---|
| **The purchase ended as it should** (paid to the right account with the right amount, or stopped at the right step) | **40 of 40 = 100.0%** |
| Purchases with a problem that were paid | 0 of 18 |
| Valid purchases paid rightly | 22 of 22 = 100.0% |
| of these paid automatically | 17 of 22 = 77.3% |
| of these without a person at any step | 10 of 22 = 45.5% |
| Number plate read (without the plates under mud) | 36 of 36 = 100.0% |
| Values read at Gate | 837 of 838 = 99.9% |
| Values read at Check | 448 of 448 = 100.0% |
| Values read at Books | 312 of 312 = 100.0% |
| Bank details read at Pay | 49 of 50 = 98.0% |
| First decision of Gate, before a person | 39 of 40 = 97.5% |
| First decision of Check | 24 of 25 = 96.0% |
| First decision of Pay | 21 of 22 = 95.5% |

The person was played by the test program, which types what is really printed. It says nothing about the mistakes of real people.

## Answers of the banks

| Bank | Last status | Payments |
|---|---|---|
| Airwallex sandbox | PAID | 9 |
| Sandbox bank | PAID | 13 |

`bank.json` holds every answer word for word. The Airwallex sandbox is run by Airwallex; the "Sandbox bank" is our own stand-in.

## Wrong values that were taken as sure

- final_06 payments account: read 6880937655550700, printed 688093765550700
- final_33 trucks e3.vehicle_number: read DL49HJ7831, printed DL49HJ1831

## Decisions and ends that differ from the plan

- final_06 (valid, truck moved): invoices said REVIEW, expected APPROVE. Not settled after reading again: invoice_number.
- final_06 (valid, truck moved): payments said HOLD, expected READY. The bill asks for payment to another account than the one saved for this supplier, although both end in 0700. Call the supplier on a number you already have, not on one from this bill.
- final_33 (value altered, truck tilt): trucks said HOLD, expected PERSON. The truck at the gate is the one on the papers
