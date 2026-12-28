# Scenarios

Every case that a receiving company is likely to meet, from the best to the worst, sent through the application. All papers, firms, numbers and accounts are invented; the mailbox is a folder with .eml files and the bank is a sandbox. The kind of case comes from the public sources below. What must happen was written down in `make.py` before the application saw the papers, and the person is played by the program. After the first runs we corrected some drawn papers and expectations that were wrong themselves; the short Hindi notice (Q05) was not found at first, and that fault of the application is repaired. What still goes another way is marked **no**: these cases ended safely, with a person or without an answer. These cases were drawn to show the application, so they are no measure of its accuracy: for that see the test sets of each track.

```bash
python suite/scenarios/play.py            # saved answers, no key; the application stays open afterwards
python suite/scenarios/play.py --hosted   # Patram reads everything again
```

**90 of 93 ended as written down before.**

## Track 1: papers of a truck (13 of 15)

| | Case | Comes by | First answer | End | As planned | In the application |
|---|---|---|---|---|---|---|
| T01 | Everything agrees, sent by email | email | GO | arrived, GO | yes | TX-000001 |
| T02 | Three quick phone photos | phone | GO | GO on the phone | yes | TX-000002 |
| T03 | One digit of the vehicle number differs ([public case](https://www.livelaw.in/pdf_upload/hindustan-herbal-cosmetics-tax-515024.pdf)) | email | HOLD | refused | yes | TX-000003 |
| T04 | Two letters of the vehicle number are swapped ([public case](https://www.livelaw.in/pdf_upload/hindustan-herbal-cosmetics-tax-515024.pdf)) | phone | HOLD | refused | yes | TX-000004 |
| T05 | E-way bill ended on the way; the carrier shows the extension ([public case](https://www.taxmann.com/post/blog/no-penalty-for-expired-e-way-bill-due-to-vehicle-breakdown-hc)) | email | HOLD | allowed | yes | TX-000005 |
| T06 | Value on the e-way bill differs ([public case](https://taxmann.com/post/blog/hc-upheld-penalty-imposed-after-detention-as-gst-e-way-bill-was-not-extended-before-expiry)) | upload | PERSON | refused | **no** | TX-000006 |
| T07 | Four packages are missing on the lorry receipt | phone | HOLD | refused | yes | TX-000007 |
| T08 | E-way bill of another invoice | upload | HOLD | refused | yes | TX-000008 |
| T09 | Buyer GSTIN of another branch ([public case](https://tallysolutions.com/gst/why-input-tax-credit-itc-is-lower/)) | email | HOLD | refused | yes | TX-000009 |
| T10 | A stamp covers the value; a person reads it on the paper | phone | PERSON | GO | yes | TX-000010 |
| T11 | Vehicle number crossed out and written again by hand ([public case](https://www.livelaw.in/pdf_upload/hindustan-herbal-cosmetics-tax-515024.pdf)) | upload | PERSON | refused | yes | TX-000011 |
| T12 | The lorry receipt was forgotten | email | UNCLEAR | put aside | yes |  |
| T13 | A weighbridge slip instead of the lorry receipt | phone | PERSON | refused | **no** | TX-000012 |
| T14 | Another truck stands at the gate ([public case](https://www.tribuneindia.com/news/himachal/highway-heist-transport-officials-crack-code-of-overload-syndicate)) | upload | HOLD | refused | yes | TX-000013 |
| T15 | Good papers from an unknown address ([public case](https://www.deccanherald.com/india/karnataka/manipal-technologies-limited-lured-into-sending-rs-104-crore-to-the-account-of-cyber-fraudsters-3787920)) | email | GO | waits for a person | yes |  |

## Track 2: questions to the archive (13 of 14)

| | Case | Comes by | First answer | End | As planned | In the application |
|---|---|---|---|---|---|---|
| Q01 | Within how many hours must damaged packages be reported to Konkan Supplies? | question | ANSWER | 48 hours | yes |  |
| Q02 | What does one package of steel fasteners cost from 10 December 2026? | question | ANSWER | Rs 2,450.00 | yes |  |
| Q03 | Up to which amount may a purchase be approved with one signature now? | question | ANSWER | Rs 35,000 | yes |  |
| Q04 | Which circular was replaced by circular TW/PUR/15? | question | ANSWER | TW/PUR/09 | yes |  |
| Q05 | सूरत से जलगांव का नया भाड़ा कितना है? | question | ANSWER | 2,340 rupees per ton | yes |  |
| Q06 | क्षतिग्रस्त पैकेज की सूचना कोंकण सप्लाइज को कितने घंटों के भीतर देनी है? | question | ANSWER | 48 hours | yes |  |
| Q07 | On which day of the week are suppliers paid? | question | NOT FOUND | NOT FOUND | **no** |  |
| Q08 | What does Sagar Goods Carriers charge for one trip from Rajasthan to Gujarat? | question | ANSWER | 24,500.00 | yes |  |
| Q09 | How much is paid for each further hour that a truck waits at Gate 2? | question | ANSWER | Rs 1,150 | yes |  |
| Q10 | What is the deduction for goods with 8 percent moisture? | question | ANSWER | 2.5 | yes |  |
| Q11 | What does a pallet of cement cost? | question | NOT FOUND | NOT FOUND | yes |  |
| Q12 | What does Sagar Goods Carriers charge from Kerala to Gujarat? | question | NOT FOUND | NOT FOUND | yes |  |
| Q13 | Who signed the lease of the warehouse? | question | NOT FOUND | NOT FOUND | yes |  |
| Q14 | Up to which amount may a purchase be approved with two signatures? | question | ANSWER | Rs 2,00,000 | yes |  |

## Track 3: invoice check (14 of 14)

| | Case | Comes by | First answer | End | As planned | In the application |
|---|---|---|---|---|---|---|
| I01 | Correct invoice from another state | upload | APPROVE | approved | yes | TX-000014 |
| I02 | Correct invoice, faded scan, by email | email | APPROVE | approved | yes | TX-000015 |
| I03 | Supplier GSTIN with a wrong check digit ([public case](https://tallysolutions.com/gst/why-input-tax-credit-itc-is-lower/)) | upload | FLAG | rejected | yes | TX-000016 |
| I04 | Quantity times price is not the amount | upload | FLAG | rejected | yes | TX-000017 |
| I05 | The lines do not add up | email | FLAG | rejected | yes | TX-000018 |
| I06 | CGST and SGST on a sale from another state ([public case](https://tallysolutions.com/gst/why-input-tax-credit-itc-is-lower/)) | upload | FLAG | rejected | yes | TX-000019 |
| I07 | Tax amount too high | upload | FLAG | rejected | yes | TX-000020 |
| I08 | Old GST rate of 12 percent ([public case](https://cag.gov.in/uploads/download_audit_report/2025/Chapter-VI-069a1724c0cdaa1.48254278.pdf)) | upload | FLAG | rejected | yes | TX-000021 |
| I09 | Grand total does not follow | email | FLAG | rejected | yes | TX-000022 |
| I10 | Invoice of a day that has not come | upload | FLAG | rejected | yes | TX-000023 |
| I11 | Total smudged; a person types it from the paper | upload | REVIEW | APPROVE | yes | TX-000024 |
| I12 | Proforma invoice, no tax invoice | email | REVIEW | rejected | yes | TX-000025 |
| I13 | Supplier GSTIN is missing ([public case](https://tallysolutions.com/gst/why-input-tax-credit-itc-is-lower/)) | upload | REVIEW | rejected | yes | TX-000026 |
| I14 | Total crossed out and written again by hand | upload | REVIEW | rejected | yes | TX-000027 |

## Track 4: purchase bills (14 of 14)

| | Case | Comes by | First answer | End | As planned | In the application |
|---|---|---|---|---|---|---|
| B01 | Clear bill, credit can be claimed | phone | claim | done | yes | TX-000028 |
| B02 | Printed Hindi bill | phone | claim | done | yes | TX-000029 |
| B03 | Hindi bill book with a handwriting font | phone | claim | done | yes | TX-000030 |
| B04 | Narrow Hindi till slip | phone | claim | done | yes | TX-000031 |
| B05 | Bill from another state, bad scan | phone | claim | done | yes | TX-000032 |
| B06 | Supplier GSTIN is not valid ([public case](https://tallysolutions.com/gst/why-input-tax-credit-itc-is-lower/)) | phone | to look at: supplier_gstin | message to the supplier written | yes | TX-000033 |
| B07 | Too late: bill of February 2025 ([public case](https://tallysolutions.com/gst/why-input-tax-credit-itc-is-lower/)) | upload | too_late | review | yes | TX-000034 |
| B08 | Total does not add up | upload | to look at: round_off grand_total | review | yes | TX-000035 |
| B09 | The first bill photographed once more ([public case](https://www.gocomet.com/blog/freight-invoice-errors/)) | phone | duplicate | removed | yes | TX-000041 |
| B10 | Bill with the GSTIN of another company ([public case](https://tallysolutions.com/gst/why-input-tax-credit-itc-is-lower/)) | upload | not_your_gstin | message to the supplier written | yes | TX-000036 |
| B11 | Bill of a seller without GSTIN ([public case](https://tallysolutions.com/gst/why-input-tax-credit-itc-is-lower/)) | phone | to look at: supplier_gstin | review | yes | TX-000037 |
| B12 | Total smudged; the owner types it | phone | to look at: taxable_value cgst sgst igst round_off grand_total | done | yes | TX-000038 |
| B13 | Food for the staff: no credit, section 17(5) ([public case](https://tallysolutions.com/gst/why-input-tax-credit-itc-is-lower/)) | upload | claim | in the books without credit | yes | TX-000039 |
| B14 | No GST on the goods | phone | none | done | yes | TX-000040 |

## Payments: goods and transport (18 of 18)

| | Case | Comes by | First answer | End | As planned | In the application |
|---|---|---|---|---|---|---|
| P01 | Known supplier, known account | upload | READY | paid | yes | TX-000042 |
| P02 | Paid without a click, inside the limits | upload | READY | paid | yes | TX-000043 |
| P03 | First payment: the account is confirmed by telephone | upload | PERSON | paid | yes | TX-000045 |
| P04 | A mail asks for another account ([public case](https://www.siasat.com/hyderabad-firm-loses-rs-2-8-cr-to-fake-vendor-emails-3593687/)) | email | HOLD | rejected | yes | TX-000046 |
| P05 | The bank sends the money back; corrected and paid | upload | PERSON | paid | yes | TX-000047 |
| P06 | The same invoice a second time ([public case](https://www.gocomet.com/blog/freight-invoice-errors/)) | upload | STOP | not prepared | yes | TX-000048 |
| P07 | Price higher than in the price memo | upload | STOP | not prepared | yes | TX-000049 |
| P08 | Above the limit of the automation: a person approves | upload | READY | paid | yes | TX-000044 |
| P09 | The invoice did not pass its check | upload | refused | refused | yes | TX-000050 |
| P10 | No bank details on the invoice | upload | READY | paid | yes | TX-000051 |
| P11 | A stamp covers the account number | upload | PERSON | paid | yes | TX-000052 |
| P12 | The cancelled cheque is in another name ([public case](https://medicaldialogues.in/news/industry/pharma/ahmedabad-pharma-firm-duped-of-rs-50-lakh-in-email-spoofing-fraud-167203)) | upload | PERSON | rejected | yes | TX-000053 |
| P13 | The last day to pay has passed | upload | READY | paid | yes | TX-000054 |
| F01 | Transport at the agreed price | upload | READY | paid | yes | TX-000055 |
| F02 | The carrier asks for more than agreed | upload | HOLD | not paid | yes | TX-000056 |
| F03 | No agreed price; the price is added, then paid | upload | PERSON | paid | yes | TX-000057 |
| F04 | The sender has paid the transport | upload | HOLD | not paid | yes | TX-000058 |
| F05 | The same lorry receipt for a second trip ([public case](https://www.gocomet.com/blog/freight-invoice-errors/)) | upload | HOLD | not paid | yes | TX-000059 |

## Books, tax returns and bank forms (18 of 18)

| | Case | Comes by | First answer | End | As planned | In the application |
|---|---|---|---|---|---|---|
| R01 | First day: the opening balances | entry | ["Assets are equal to liabilities and owner's funds", True] | both sides agree | yes |  |
| R02 | September: tax must be paid in cash | entry | 18000.0 | 18,000.00 to pay | yes |  |
| R03 | The challan of September is paid on 19 October | entry | 18000.0 | 18,000.00 paid, in October | yes |  |
| R04 | October: a purchase, no sale: the credit is carried on | entry | 11929.1 | 11,929.10 left | yes |  |
| R05 | November: a sale to another state, paid with the credit of October | entry | [9000.0, 0.0, 0.0, 2929.1] | 9,000.00 used, no cash, 2,929.10 left | yes |  |
| R06 | GSTR-1 shows the customer with a GSTIN by itself | entry | True | invoice TW/88 | yes |  |
| R07 | A customer has not paid for 104 days | entry | 23600.0 | 23,600.00 in 91 to 180 days | yes |  |
| R08 | December: a sale from the phone, sent twice, counts once | entry | [22000.0, 3700.0] | 22,000.00 sales, 3,700.00 GST | yes |  |
| R09 | December: more credit than tax | entry | 0.0 | no cash | yes |  |
| R10 | Credit on hold is shown and not claimed | entry | 2084.92 | above 0 | yes |  |
| R11 | The stock was counted long ago | entry | The stock was last counted on 2026-08-31. Bills and sales after that day change the stock, so count it again for an exact profit. | the report asks for a new count | yes |  |
| R12 | After the count: a loss | entry | -1293396.45 | profit below 0 | yes |  |
| R13 | Drawing power is less than the bank has lent | entry | [['Drawing power', '', 41300.0]] | below 700,000.00 | yes |  |
| R14 | A day that has not come, a GSTIN that is not valid | entry | ['this day has not come yet', 'this GSTIN is not valid'] | both refused | yes |  |
| R15 | A wrong entry is taken back; the reason stays | entry | LG-000012 | not in the table | yes |  |
| R16 | Every check of every report | entry | 19 reports | all hold | yes |  |
| R17 | 38 entries against Beancount | entry | 243 figures, 0 differ | no figure differs | yes |  |
| R18 | 38 entries against a second calculation of the tax and bank forms | entry | 396 figures, 0 differ | no figure differs | yes |  |
