# Every page: filled, and tried

Made by `python suite/pages_test.py`, on the data of [the scenarios](../scenarios/RESULTS.md), all invented. Every call goes to the address that the page itself uses.

**57 of 57 attempts ended as they must.** 43 try to change something that must stay; 14 change something that a person may change.

| Page | What was tried | Must be | Was | Answer |
|---|---|---|---|---|
| Gate Clearance | Another invoice number on papers that passed | refused | refused | these papers passed every check, so their values stay as they are |
| Gate Clearance | A value that was read for certain, on papers that are held | refused | refused | invoice number: Patram read this value for certain, so it stays as it is printed. If the paper is wrong, use corrected papers |
| Gate Clearance | The step marked as passed although it is held | refused | refused | this step has not passed |
| Gate Clearance | A decision without a reason | refused | refused | write a short reason first |
| Gate Clearance | A decision with a reason | saved | saved |  |
| Gate Clearance | The decision changed afterwards | refused | refused | a person decided this already. A decision is not changed; use corrected papers |
| Invoice Verification | Another invoice number on papers that passed | refused | refused | these papers passed every check, so their values stay as they are |
| Invoice Verification | A value that was read for certain, on papers that are held | refused | refused | invoice number: Patram read this value for certain, so it stays as it is printed. If the paper is wrong, use corrected papers |
| Invoice Verification | The step marked as passed although it is held | refused | refused | this step has not passed |
| Invoice Verification | A decision without a reason | refused | refused | write a short reason first |
| Invoice Verification | A decision with a reason | saved | saved |  |
| Invoice Verification | The decision changed afterwards | refused | refused | a person decided this already. A decision is not changed; use corrected papers |
| Purchase Register | grand total of a bill in the books | refused | refused | locked |
| Purchase Register | invoice number of a bill in the books | refused | refused | locked |
| Purchase Register | supplier gstin of a bill in the books | refused | refused | locked |
| Purchase Register | invoice date of a bill in the books | refused | refused | locked |
| Purchase Register | GST lines of a bill in the books | refused | refused | locked |
| Purchase Register | A printed total that was read for certain, before booking | refused | refused | locked |
| Purchase Register | A value in doubt, completed by a person | saved | saved |  |
| Purchase Register | A bill removed after its payment | refused | refused | this bill has a payment (paid), so it stays as it is |
| Supplier Payments | A payment with another amount | refused | refused | the values of a payment are those of the bill in the books and cannot be changed |
| Supplier Payments | A payment for another GSTIN | refused | refused | the values of a payment are those of the bill in the books and cannot be changed |
| Supplier Payments | A payment for another invoice | refused | refused | the values of a payment are those of the bill in the books and cannot be changed |
| Supplier Payments | A payment that names a step which did not pass | refused | refused | the step Check has not passed for this purchase |
| Supplier Payments | Another account on a paid bill | refused | refused | this payment is not open |
| Supplier Payments | A paid bill approved again | refused | refused | this payment is not open |
| Supplier Payments | A paid bill refused | refused | refused | this payment is closed |
| Payment Automation | The limits | saved | saved |  |
| Payment Automation | A limit of zero | refused | refused | [{'type': 'greater_than', 'loc': ['body', 'limit'], 'msg': 'Input should be greater than 0', 'input': 0, 'ctx': {'gt': 0 |
| Freight & Rates | Another weight than on the lorry receipt | refused | refused | weight kg: Patram read this value for certain, so it stays as it is printed |
| Freight & Rates | The transport marked as paid by hand | refused | refused | only G2B itself writes this |
| Freight & Rates | An agreed price ended, with a reason | saved | saved |  |
| Freight & Rates | An ended price ended again | refused | refused | this price has ended already |
| Vendor Directory | Contact and telephone | saved | saved |  |
| Vendor Directory | Another GSTIN for the same vendor | refused | refused | the GSTIN of a supplier and the name of a transport company cannot be changed. Add a new vendor |
| Vendor Directory | The first contact again | saved | saved |  |
| Customer Billing | The amount of a bill that was sent | refused | refused | Method Not Allowed |
| Customer Billing | A paid bill cancelled | refused | refused | Money came in for this bill. Withdraw that entry first |
| Customer Billing | A bill with another total than the program worked out | refused | refused | The amount is now 8637.60: a price changed. Look at it again |
| Journal Entry | The amount of an entry | refused | refused | Not Found |
| Journal Entry | An entry taken back, with a reason | saved | saved |  |
| Journal Entry | The same entry taken back again | refused | refused | only an entry that a person made can be withdrawn here, and only once |
| Journal Entry | An entry that came from a paid bill, taken back | refused | refused | only an entry that a person made can be withdrawn here, and only once |
| Records of G2B itself | An event written into the diary of a purchase | refused | refused | only G2B itself writes this |
| Records of G2B itself | A go-ahead made without papers | refused | refused | only G2B itself writes this |
| Records of G2B itself | An inbox item marked as started | refused | refused | only G2B itself writes this |
| Company Profile | Name, place and contact | saved | saved |  |
| Company Profile | A GSTIN that is too short | refused | refused | [{'type': 'string_pattern_mismatch', 'loc': ['body', 'gstin'], 'msg': "String should match pattern '^([0-9A-Z]{15})?$'", |
| Email Integration | Known senders and waiting room | saved | saved |  |
| Email Integration | A sender that is no address | refused | refused | nobody is not an email address, a domain such as @supplier.in, or a phone number |
| Email Integration | Name of a person who gets the go-ahead | saved | saved |  |
| Email Integration | The first name again | saved | saved |  |
| Users & Roles | Name and rights of an account | saved | saved |  |
| Users & Roles | An account without any part of the company | refused | refused | Choose at least one part of the company |
| Folders & Drives | How often a source is read | saved | saved |  |
| Connections & Keys | Keys that the sandbox bank does not know | refused | refused | The sandbox did not accept these keys. Nothing was changed |
| Connections & Keys | The address for real money | refused | refused | [{'type': 'literal_error', 'loc': ['body', 'address'], 'msg': "Input should be 'https://api.sandbox.airwallex.com' or 'h |

## Entries on each page

| Page | Entries |
|---|---|
| Purchases | 91 |
| Document Inbox | 16 |
| Gate Clearance | 43 |
| Dispatch Approval | 9 |
| Arrival Log | 5 |
| Gate Camera | 11 |
| Document Library | 112 |
| Ask Patram | 15 |
| Invoice Verification | 31 |
| Vendor Directory | 11 |
| Supplier Payments | 14 |
| Freight & Rates: trips | 32 |
| Freight & Rates: agreed prices | 10 |
| Purchase Register | 20 |
| Customer Billing: prices | 11 |
| Customer Billing: bills | 11 |
| Customer Billing: money received | 11 |
| General Ledger, Journal Entry: own entries | 27 |
| Purchase Report | 76 |
| Users & Roles: Root | 6 |
| Users & Roles: Truck company | 6 |
| Users & Roles: Warehouse | 6 |
| Users & Roles: Warehouse, may release payments | 6 |
| Users & Roles: Operations | 6 |
| Mobile Devices: transport | 5 |
| Mobile Devices: staff | 5 |
| Mobile Devices: shop | 5 |
| Email Integration: people who get the go-ahead | 6 |
| Email Integration: known senders | 8 |
| Folders & Drives | 8 |
| Camera Setup: folders | 6 |
| Document Upload: programs with a key | 6 |
| Report: All entries | 216 |
| Report: Trial balance | 31 |
| Report: Profit and loss | 18 |
| Report: Balance sheet | 18 |
| Report: Bills to pay | 19 |
| Report: Customers who owe | 13 |
| Report: Money of the company | 8 |
| Report: Loan form: past performance | 10 |
| Report: Working capital (CMA) | 24 |
| Report: Stock statement | 11 |
| Report: GST history | 43 |
| Report: GSTR-3B, monthly | 16 |
| Report: GSTR-1, monthly sales | 22 |
| Report: GSTR-9, annual | 12 |
| Report: Income tax, ITR-4 | 22 |
