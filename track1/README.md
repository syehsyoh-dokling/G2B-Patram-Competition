# Track 1: GST invoice approval with "check, or hand to a person"

> **Not the Track 1 entry.** Invoice approval is one of the 18 templates, so the entry is [`dispatch/`](dispatch/README.md).
> This folder holds the GST rules, prompts and test invoices that Tracks 3 and 4 use.

A Playground workflow for one real Indian paperwork process: approving a supplier's GST tax
invoice before payment. It uses the same idea as the Track 3 orchestrator in this repo:
Patram only copies what is printed, plain code checks it, and anything Patram cannot read
goes to a person instead of being guessed.

## Workflow (Playground blocks)

1. **Document**: one invoice page (PNG or PDF).
2. **Classify** (optional): "GST tax invoice" or "other". Anything else goes to Review.
3. **Extract**: the fields in `invoice_schema.json`, with the instruction in `extract_prompt.md`.
   Patram copies values exactly, even wrong ones, and lists unreadable fields.
   The tax rate is copied per line (CGST 2.5%, SGST 2.5%); `prepare()` in `rules.py` adds them up.
4. **Check, rules in code**: the ten rules in `rules.py` (standard library only):

   | Rule | What it checks |
   |---|---|
   | R1 | Supplier GSTIN format and check digit |
   | R2 | Buyer GSTIN format and check digit, if printed |
   | R3 | Quantity x rate, less the discounts printed in the row, = amount, on every line. An amount of 0 is goods given free |
   | R4 | Line amounts add up to the taxable value |
   | R5 | Same state: CGST = SGST, no IGST. Different state: IGST only |
   | R6 | Total tax = GST rate x taxable value |
   | R7 | GST rate is an allowed slab (0, 0.25, 3, 5, 18, 40 percent; verify against the current notification) |
   | R8 | Taxable value + taxes + round-off = grand total, round-off at most 1 rupee. If no round-off is printed, only the nearest whole rupee is accepted |
   | R9 | Invoice date is valid, from 1 Jul 2017 to the check date |
   | R10 | Same supplier GSTIN + invoice number not already seen in the batch (needs the whole batch) |

   A page whose title is not "Tax invoice" (proforma, delivery challan) goes to REVIEW.

5. **Decision**
   - APPROVE: every rule passes and every field was read with confidence.
   - FLAG: the invoice breaks a rule; the failed rules are named.
   - REVIEW (a person signs off): a required field is missing, unreadable or a guess.

## Test cases

`cases/` holds 50 planned simulations made by `make_invoices.py` (seed 11): 17 clean, 25 with errors
(every rule R1-R10 fails at least once, alone and in combinations) and 8 that must go to a person
(smudged, stamped, torn or hand-altered pages, missing GSTIN, proforma invoice, delivery challan).
They cover same-state and inter-state supply, every GST 2.0 slab plus the old 12% and 28%, 1-6 lines,
B2B and B2C, clean and poor scans (skewed, blurred, noisy, faded), and 12 kinds of Indian approvers
(kirana owner, MSME clerk, contractor site office, hospital, school, CA firm, jeweller, restaurant,
housing society, online seller, farmer producer organisation, cafe). Each case carries an impact
record; `impact_report.py` turns it into IMPACT.md for the write-up.
Every name says SYNTHETIC, every PAN inside a GSTIN starts with ZZZ, and each page carries a
banner. The generator runs each case through `rules.py` and stops if the decision is not the
planned one, so labels and rules cannot drift apart.

`cases/cases.csv` lists the expected decision per case. Its last column says what is wrong; do
not feed that column into the workflow.

## Scoring

- Playground results: fill `results_template.csv` (case_id, decision, failed_rules, and the
  Extract JSON in fields_json if available), then `python track1/score.py results.csv`.
- Same workflow in code, with Patram, for a reproducible reference and a baseline:
  `python track1/run_reference.py --reader hf --dtype float16`
  (modes: baseline = Patram decides alone; single = one Extract + rules; dual = two Extracts must agree, else REVIEW).

The headline number is **silent approvals**: invoices approved although they should have been
flagged or reviewed. That is the error that costs money.
