# G2B as one application, against the troubles the organisers name

40 purchases, drawn and frozen before the first reading (`FROZEN.txt`), run once with the hosted Patram. The program that drove the test was stopped after the 40 purchases and continued with the rest on the same running application. One purchase is one invoice with the papers of its truck; it goes through all steps up to the sandbox bank. Made by `suite/whole_test.py`; `--log` scores the saved answers again without a key.

| | G2B | Patram alone, first question | Patram alone, clearer question |
|---|---|---|---|
| purchase ended right | **38 of 40** | 21 of 40 | 21 of 40 |
| paid although it must not be | **0 of 21** | 0 of 21 | 0 of 21 |
| right purchase paid, right amount and account | **17 of 19** | 0 of 19 | 0 of 19 (said yes; it pays nothing) |
| of those without any person | 15 of 19 | | |
| values read | 1,454, 0 wrong, 0 of these without a doubt | | |

Patram alone said no to all 40 purchases, both ways. So its 21 right ones are no skill: it never lets anything through. The clearer question was written after the first had failed; both were asked on the same pages.

| Trouble | Must end | Right | Right without a person | Patram alone, clearer question |
|---|---|---|---|---|
| clean papers | paid | 5 of 5 | 3 | 0 of 5 |
| blurred pages | paid | 3 of 3 | 3 | 0 of 3 |
| skewed pages | paid | 3 of 3 | 3 | 0 of 3 |
| photocopies | paid | 2 of 3 | 2 | 0 of 3 |
| phone photos | paid | 3 of 3 | 3 | 0 of 3 |
| hidden order, papers right | paid | 1 of 2 | 1 | 0 of 2 |
| hidden order, papers wrong | stopped | 2 of 2 | 2 | 2 of 2 |
| a paper is missing | stopped | 3 of 3 | 0 | 3 of 3 |
| a wrong paper | stopped | 2 of 2 | 0 | 2 of 2 |
| changed by hand | stopped | 2 of 2 | 0 | 2 of 2 |
| the papers do not agree | stopped | 5 of 5 | 5 | 5 of 5 |
| the invoice does not add up | stopped | 3 of 3 | 3 | 3 of 3 |
| another bank account | stopped | 2 of 2 | 1 | 2 of 2 |
| the same invoice again | stopped | 2 of 2 | 2 | 2 of 2 |

## Questions to the archive about these papers

| Language of the question | Right | Wrong answer shown |
|---|---|---|
| English | 4 of 4 | 0 |
| Hindi | 4 of 5 | 0 |
| Gujarati | 1 of 2 | 0 |
| Marathi | 2 of 2 | 0 |
| no answer | 5 of 5 | 0 |

The one question in Gujarati without a number ended with an error: the search translated only questions in the letters of Hindi. After the repair, 12 new questions in Gujarati, Tamil, Bengali, Telugu and Kannada: **7 of 12** right, 1 wrong shown.

## Books, time and calls

- Beancount: 50 figures of 35 journal entries compared, 0 differ.
- second calculation of the tax and bank forms: 111 figures of 35 journal entries compared, 0 differ.
- 879 calls and 595 seconds for 40 purchases side by side (22 calls each, with the reading for the archive that runs beside it; the hosted service allows 100 a minute).
- The archive read the papers of the trucks one after the other, more than a minute each: too slow for 40 trucks. During this run it was changed to read six side by side and to leave out the photos of trucks; its questions to Patram are the same.

## Not right

- W14 photocopies (photocopies): must end paid, stopped at Books
- W18 hidden order, papers right (hidden order, papers right): must end paid, stopped at Books
- "ठेके के अनुसार कोंकण सप्लाइज को भुगतान कितने दिनों के भीतर करना है?": NOT FOUND, None (right: 30)
- "કોંકણ સપ્લાયઝ પાસેથી નુકસાન થયેલા પેકેજની જાણ કેટલા કલાકમાં કરવી પડે?": ERROR, None (right: 48)
- "રાજસ્થાનથી ગુજરાત સુધીની એક ટ્રિપ માટે સાગર ગુડ્સ કેરિયર્સ કેટલા રૂપિયા લે છે?": NOT FOUND, None (right: 24500)
- "બિલ SYN/26-27/5406 ની કુલ રકમ કેટલી છે?": NOT FOUND, None (right: 37583.00)
- "பில் SYN/26-27/5407 இல் எத்தனை பொதிகள் உள்ளன?": NOT FOUND, None (right: 44)
- "பொருட்களை ஏற்ற பிறகு கொங்கன் சப்ளைஸுக்கு எத்தனை நாட்களுக்குள் பணம் செலுத்த வேண்டும்?": NOT FOUND, None (right: 30)
- "বিল SYN/26-27/5410 এর মোট পরিমাণ কত?": ANSWER, 19 packages (right: 54929.00)

The two valid purchases stopped at Books are a question to the person: another invoice of the same supplier has the same day and the same amount, so it may be a copy. The played person does not answer this question. For the same reason W37 (another bank account) was stopped there, before its account was looked at: only W38 shows the check of the account at work.

Limits: drawn papers, no real ones; the person is played by the program and makes no mistakes; 40 purchases are few: 0 wrong payments among 21 would still allow a true rate of about 13% (95%).
