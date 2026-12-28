# Track 1 impact: GST invoice approval, 50 synthetic simulations

## The problem

Before a business pays a supplier, someone checks the GST tax invoice: the supplier's GSTIN, the line arithmetic, the tax split between CGST/SGST and IGST, the rate, the totals and the date. A mistake that slips through costs money twice: the overpayment itself, and input tax credit that can be blocked when the invoice is not valid. The people who do this check are usually not accountants with software: a shop owner, a site office, a school administrator, a housing-society treasurer. The supplier on the other side is often a small business waiting for payment.

The set has 50 invoices: 17 correct, 25 with one or more errors, and 8 that a person must look at (unreadable, altered, or not a tax invoice).

## Expected impact if every decision is right

- Rupees at risk caught before payment: **Rs 837,625**
- Rupees held for a person to check instead of paid on a guess: **Rs 736,847**
- Correct invoices approved with no manual check: **17 of 17**

## Who is helped

| Who approves the invoice | Invoices | Approve / Flag / Review | Rupees at risk caught | Held for review |
|---|---|---|---|---|
| Owner of a jewellery shop, Thrissur | 4 | 2 / 2 / 0 | Rs 679,682 | Rs 0 |
| Treasurer of a housing society, Mumbai | 3 | 1 / 2 / 0 | Rs 58,632 | Rs 0 |
| Administrator of a private school, Jaipur | 4 | 1 / 2 / 1 | Rs 38,621 | Rs 231,722 |
| Owner of a kirana (neighbourhood grocery) store, Pune | 6 | 2 / 3 / 1 | Rs 29,392 | Rs 8,582 |
| Accounts clerk at a small auto-parts maker (MSME), Chennai | 6 | 2 / 3 / 1 | Rs 13,688 | Rs 31,077 |
| Owner of a cafe, Hyderabad | 4 | 2 / 2 / 0 | Rs 6,360 | Rs 0 |
| Small online seller on a marketplace, Delhi | 4 | 1 / 2 / 1 | Rs 3,740 | Rs 15,518 |
| Farmer producer organisation buying inputs for members, Nashik | 3 | 1 / 2 / 0 | Rs 2,963 | Rs 0 |
| Site office of a civil contractor, Bengaluru | 6 | 2 / 3 / 1 | Rs 1,615 | Rs 380,033 |
| Articled assistant at a CA firm keeping books for many clients, Ahmedabad | 3 | 1 / 1 / 1 | Rs 1,180 | Rs 48,061 |
| Owner of a family restaurant, Kolkata | 3 | 1 / 1 / 1 | Rs 1,121 | Rs 12,927 |
| Purchase officer at a private hospital, Lucknow | 4 | 1 / 2 / 1 | Rs 631 | Rs 8,927 |

## What each check prevents

| Problem | Cases |
|---|---|
| input tax credit can be blocked (invalid GSTIN or date) | 7 |
| overpayment | 4 |
| underbilling, likely dispute with supplier | 4 |
| wrong tax amount | 4 |
| a line amount does not match quantity x rate | 3 |
| tax paid under the wrong head | 3 |
| tax charged at a slab not in force | 2 |
| duplicate payment | 2 |
| proforma invoice is not a tax invoice | 1 |
| delivery challan is not a tax invoice | 1 |

All invoices, names and GSTINs are synthetic (every PAN part starts with ZZZ). Rupee figures are arithmetic on these invoices, not estimates of national savings. The rules on input tax credit and GST slabs are summarised for illustration; check them against the current law before quoting them.
