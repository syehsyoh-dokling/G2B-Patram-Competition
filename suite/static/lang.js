"use strict";
// English or Hindi for the words of the program. The pages are written in English; in Hindi each text is replaced as it appears.
// What stands in a document, names, numbers and the longer explanations stay as they are: a text that is not in this list is shown in English.

const HINDI = {
  // menu
  "Dashboard": "डैशबोर्ड", "POs & Contracts": "क्रय आदेश और अनुबंध", "Truck Tracking": "ट्रक ट्रैकिंग", "Document Inbox": "दस्तावेज़ इनबॉक्स", "Manual Gate Clearance": "गेट पर मैनुअल जाँच", "Gate Clearance": "गेट जाँच",
  "Dispatch Approval": "रवानगी की मंज़ूरी", "Arrival Log": "आगमन सूची", "Gate Camera": "गेट कैमरा", "Live Archive": "लाइव संग्रह", "Document Library": "दस्तावेज़ लाइब्रेरी", "Ask Patram": "पत्रम से पूछें",
  "Invoices & Payments": "बिल और भुगतान", "Invoice Verification": "बिल की जाँच", "Vendor Directory": "विक्रेता सूची", "Supplier Payments": "आपूर्तिकर्ता भुगतान", "Freight & Rates": "भाड़ा और दरें",
  "Books & Ledger": "बही-खाता", "Purchase Register": "खरीद रजिस्टर", "Customer Billing": "ग्राहक बिल", "General Ledger": "सामान्य खाता", "Financial Statements": "वित्तीय विवरण", "Bank & Loan Reports": "बैंक और ऋण रिपोर्ट", "Journal Entry": "जर्नल प्रविष्टि",
  "Reconciliation": "मिलान", "Purchase Report": "खरीद रिपोर्ट", "Payment History": "भुगतान इतिहास", "GST History": "GST इतिहास", "Tax Returns": "कर रिटर्न", "User Management": "उपयोगकर्ता प्रबंधन", "Users & Roles": "उपयोगकर्ता और भूमिकाएँ", "Mobile Devices": "मोबाइल उपकरण",
  "System Settings": "सिस्टम सेटिंग", "Setup Checklist": "सेटअप सूची", "Upload Any Document": "कोई भी दस्तावेज़ अपलोड करें", "Company Profile": "कंपनी प्रोफ़ाइल", "Connections & Keys": "कनेक्शन और कुंजियाँ", "AI Model": "AI मॉडल", "Email Integration": "ईमेल जोड़ें",
  "Folders & Drives": "फ़ोल्डर और ड्राइव", "Camera Setup": "कैमरा सेटअप", "Document Upload": "दस्तावेज़ अपलोड", "Payment Automation": "स्वचालित भुगतान", "System Health": "सिस्टम की स्थिति", "Accuracy Results": "सटीकता के परिणाम",
  "Menu": "मेनू", "Log out": "लॉग आउट", "Powered by Patram 1.5": "पत्रम 1.5 द्वारा संचालित", "Verify Prior to Pay": "भुगतान से पहले जाँच", "Settings": "सेटिंग", "Demo visitor": "डेमो अतिथि",
  "Demo: saved answers, no network. Works for the sample papers.": "डेमो: सहेजे हुए उत्तर, बिना नेटवर्क। नमूना दस्तावेज़ों के साथ काम करता है।",
  // the first page
  "Every purchase verified.": "हर खरीद की जाँच।", "Every payment justified.": "हर भुगतान का आधार।", "Test results (demo only): see here": "जाँच के परिणाम (केवल डेमो): यहाँ देखें", "Log in": "लॉग इन", "Email": "ईमेल", "Password": "पासवर्ड",
  "Forgot password?": "पासवर्ड भूल गए?", "I have a code": "मेरे पास कोड है", "Demo only": "केवल डेमो", "No account yet? Contact your supervisor: they create your account and give you a code.": "खाता नहीं है? अपने पर्यवेक्षक से संपर्क करें: वे खाता बनाकर आपको कोड देंगे।",
  "No account needed. Sample papers and saved answers, apart from the real company.": "खाते की ज़रूरत नहीं। नमूना दस्तावेज़ और सहेजे हुए उत्तर, असली कंपनी से अलग।", "Every bill passes four checks before money moves": "पैसा जाने से पहले हर बिल चार जाँचों से गुज़रता है",
  "1. Truck at the gate": "1. गेट पर ट्रक", "2. Invoice check": "2. बिल की जाँच", "3. Purchase books": "3. खरीद बही", "4. Payment": "4. भुगतान",
  "The number plate, the tax invoice, the e-way bill and the lorry receipt must name the same truck and the same goods.": "नंबर प्लेट, टैक्स इनवॉइस, ई-वे बिल और लॉरी रसीद में एक ही ट्रक और एक ही माल होना चाहिए।",
  "The GST numbers, the tax and the sums are worked out again.": "GST नंबर, कर और जोड़ की दोबारा गणना होती है।", "The bill enters the register, with its tax credit.": "बिल अपने टैक्स क्रेडिट के साथ रजिस्टर में दर्ज होता है।", "Only to the account you confirmed, and never twice.": "केवल आपके पुष्ट किए खाते में, और कभी दो बार नहीं।",
  "Paid once": "एक बार भुगतान", "G2B on your phone": "आपके फ़ोन पर G2B", "Download the Android app": "Android ऐप डाउनलोड करें", "Send the papers of a truck as photos instead of an email. The phone rings when the truck may drive, or when a payment waits for your approval.": "ट्रक के कागज़ ईमेल के बजाय फ़ोटो से भेजें। ट्रक चल सकता हो या भुगतान आपकी मंज़ूरी की प्रतीक्षा में हो, तो फ़ोन बजता है।",
  "Patram 1.5 reads the papers. A program checks every number.": "पत्रम 1.5 कागज़ पढ़ता है। प्रोग्राम हर संख्या जाँचता है।", "Pause": "रोकें", "Play": "चलाएँ", "Try a wrong lorry receipt": "ग़लत लॉरी रसीद आज़माएँ", "Correct the lorry receipt": "लॉरी रसीद ठीक करें",
  "A truck is coming to the gate.": "एक ट्रक गेट पर आ रहा है।", "The truck at the gate is the truck on the papers.": "गेट पर वही ट्रक है जो कागज़ों में है।", "The lorry receipt names another truck. The gate stays shut.": "लॉरी रसीद में दूसरा ट्रक है। गेट बंद रहेगा।", "The papers of the next truck are here before the truck.": "अगले ट्रक के कागज़ ट्रक से पहले आ गए हैं।",
  "Checking the tax invoice.": "टैक्स इनवॉइस की जाँच हो रही है।", "Checking the e-way bill.": "ई-वे बिल की जाँच हो रही है।", "Checking the E-way bill.": "ई-वे बिल की जाँच हो रही है।", "Checking the lorry receipt.": "लॉरी रसीद की जाँच हो रही है।",
  "Company": "कंपनी", "Your name": "आपका नाम", "Create the account": "खाता बनाएँ", "Your first login": "आपका पहला लॉगिन", "Code": "कोड", "Back": "वापस",
  // papers
  "Tax invoice": "टैक्स इनवॉइस", "E-way bill": "ई-वे बिल", "Lorry receipt": "लॉरी रसीद", "Picture of the truck": "ट्रक की फ़ोटो", "Truck": "ट्रक", "Weighment slip": "तौल पर्ची", "Packing list": "पैकिंग सूची", "Another paper": "अन्य कागज़", "Not clear": "स्पष्ट नहीं", "Purchase order": "क्रय आदेश", "Contract": "अनुबंध",
  // Manual Gate Clearance
  "For a truck whose tax invoice, e-way bill or lorry receipt never came by email, folder or phone. Choose the documents that the driver really carries, add a file for each, and submit. They join the other papers in the Document Inbox, and the same check follows: do the truck and its papers belong together?":
    "उस ट्रक के लिए जिसका टैक्स इनवॉइस, ई-वे बिल या लॉरी रसीद ईमेल, फ़ोल्डर या फ़ोन से नहीं आई। वही दस्तावेज़ चुनें जो ड्राइवर के पास सचमुच हैं, हर एक की फ़ाइल जोड़ें और जमा करें। वे दस्तावेज़ इनबॉक्स में बाकी कागज़ों के साथ जुड़ते हैं, और वही जाँच होती है: क्या ट्रक और उसके कागज़ एक-दूसरे के हैं?",
  "Documents from the driver": "ड्राइवर से मिले दस्तावेज़", "Number of the truck, if you know it": "ट्रक का नंबर, यदि पता हो", "Day of arrival": "आने का दिन", "Choose the document": "दस्तावेज़ चुनें", "Browse file": "फ़ाइल चुनें", "Change file": "फ़ाइल बदलें", "No file yet": "अभी कोई फ़ाइल नहीं", "Remove": "हटाएँ",
  "Add another document": "एक और दस्तावेज़ जोड़ें", "Fill in sample documents": "नमूना दस्तावेज़ भरें", "Submit to the Document Inbox": "दस्तावेज़ इनबॉक्स में जमा करें", "Choose the first document that the driver carries.": "ड्राइवर के पास का पहला दस्तावेज़ चुनें।", "Every document needs its file before you can submit.": "जमा करने से पहले हर दस्तावेज़ की फ़ाइल ज़रूरी है।",
  "All documents are here. Ready to submit.": "सभी दस्तावेज़ आ गए। जमा करने के लिए तैयार।", "The documents are in the Document Inbox": "दस्तावेज़ इनबॉक्स में पहुँच गए", "Try the gate with sample papers": "नमूना कागज़ों से गेट आज़माएँ", "The papers of one truck are compared at once, without the inbox.": "एक ट्रक के कागज़ों की तुरंत तुलना होती है, इनबॉक्स के बिना।", "Use sample": "नमूना लें",
  "Papers agree": "कागज़ मेल खाते हैं", "Vehicle numbers differ": "वाहन नंबर अलग हैं", "A value is covered": "एक मान ढका हुआ है", "E-way bill ended on the way": "ई-वे बिल रास्ते में समाप्त", "With a picture of the truck": "ट्रक की फ़ोटो के साथ", "Another truck at the gate": "गेट पर दूसरा ट्रक",
  "Go": "जाने दें", "A person must look": "किसी को देखना होगा", "Hold": "रोकें", "No truck has passed yet.": "अभी कोई ट्रक पास नहीं हुआ।", "Nobody has to look.": "किसी को देखने की ज़रूरत नहीं।", "No truck is stopped.": "कोई ट्रक रोका नहीं गया।", "Number not certain": "नंबर पक्का नहीं",
  // Document Inbox
  "Papers come by email, from a folder, from the G2B app on a phone, or by hand at the gate. Patram says what each page is; the program sorts them.": "कागज़ ईमेल से, फ़ोल्डर से, फ़ोन के G2B ऐप से या गेट पर हाथ से आते हैं। पत्रम बताता है कि हर पन्ना क्या है; प्रोग्राम उन्हें छाँटता है।",
  "Check now": "अभी जाँचें", "Sources": "स्रोत", "Ready to start": "शुरू करने को तैयार", "Needs a person": "किसी व्यक्ति की ज़रूरत", "Needs you": "आपकी ज़रूरत", "Coming in": "आ रहा है", "Patram is sorting": "पत्रम छाँट रहा है", "Starting": "शुरू हो रहा है", "Started": "शुरू हो चुका", "Set aside": "अलग रखें", "Start the check": "जाँच शुरू करें",
  "Check before the drive": "चलने से पहले जाँचें", "Start without its picture": "फ़ोटो के बिना शुरू करें", "Waits for its truck": "अपने ट्रक की प्रतीक्षा", "Its truck has not come": "उसका ट्रक नहीं आया", "Its truck is here": "उसका ट्रक आ गया है", "Read this order": "यह आदेश पढ़ें", "Open the order": "आदेश खोलें", "Nothing has come in yet.": "अभी कुछ नहीं आया।",
  "This sender is not on your list.": "यह भेजने वाला आपकी सूची में नहीं है।", "Papers from the driver": "ड्राइवर के कागज़", "For: Gate Clearance": "किसके लिए: गेट जाँच", "For: Invoice Verification": "किसके लिए: बिल की जाँच", "For: Purchase Register": "किसके लिए: खरीद रजिस्टर", "For: POs & Contracts": "किसके लिए: क्रय आदेश और अनुबंध",
  "Use for: Gate Clearance": "इसके लिए लें: गेट जाँच", "Use for: Invoice Verification": "इसके लिए लें: बिल की जाँच", "Use for: Purchase Register": "इसके लिए लें: खरीद रजिस्टर", "Use for: POs & Contracts": "इसके लिए लें: क्रय आदेश और अनुबंध",
  // Gate Camera
  "Pictures from the gate": "गेट की फ़ोटो", "One or more pictures of trucks. Day and time are taken from the picture.": "ट्रकों की एक या अधिक फ़ोटो। दिन और समय फ़ोटो से लिए जाते हैं।", "Choose pictures": "फ़ोटो चुनें", "Use the sample pictures": "नमूना फ़ोटो लें", "Look through a recording": "रिकॉर्डिंग देखें", "Choose a recording": "रिकॉर्डिंग चुनें", "Use the sample recording": "नमूना रिकॉर्डिंग लें",
  "It starts at": "शुरू होने का समय", "Live cameras": "लाइव कैमरे", "Live camera": "लाइव कैमरा", "No camera is connected.": "कोई कैमरा जुड़ा नहीं है।", "Connect a live camera": "लाइव कैमरा जोड़ें", "Connect a folder or a web address": "फ़ोल्डर या वेब पता जोड़ें", "Connected": "जुड़ा हुआ", "Connected, no picture yet": "जुड़ा हुआ, अभी कोई फ़ोटो नहीं",
  "Taken by a person when the gate opened": "गेट खुलने पर ली गई फ़ोटो", "Taken when it stood still": "रुकने पर ली गई फ़ोटो", "Taken while it drove through": "गुज़रते समय ली गई फ़ोटो", "Patram is looking": "पत्रम देख रहा है", "The same truck again": "वही ट्रक फिर से", "Add its papers": "इसके कागज़ जोड़ें", "Needs no papers": "कागज़ ज़रूरी नहीं", "Waits for its papers": "अपने कागज़ों की प्रतीक्षा", "Its papers are here": "इसके कागज़ आ गए हैं", "Use the sample papers": "नमूना कागज़ लें",
  "Pictures taken when the gate opens, or taken out of a recording. Patram says whether it is a truck and reads its number; the program finds its papers. The result stands in the": "गेट खुलने पर ली गई, या रिकॉर्डिंग से निकाली गई फ़ोटो। पत्रम बताता है कि यह ट्रक है या नहीं और उसका नंबर पढ़ता है; प्रोग्राम उसके कागज़ ढूँढता है। परिणाम यहाँ है:", "log of arrivals": "आगमन सूची",
  "A film exported from the app of your camera: mp4, webm, avi, mkv, mov, ts or dav, up to 40 MB.": "आपके कैमरे के ऐप से निकाली गई फ़िल्म: mp4, webm, avi, mkv, mov, ts या dav, 40 MB तक।", "Folder": "फ़ोल्डर", "Phone": "फ़ोन",
  // users
  "Users": "उपयोगकर्ता", "User": "उपयोगकर्ता", "Role": "भूमिका", "State": "स्थिति", "Create user": "उपयोगकर्ता बनाएँ", "Change": "बदलें", "New code": "नया कोड", "Active": "सक्रिय", "Code not used yet": "कोड अभी इस्तेमाल नहीं हुआ", "The code has ended": "कोड समाप्त हो गया", "Name": "नाम", "Save": "सहेजें", "Cancel": "रद्द करें", "Yes, remove": "हाँ, हटाएँ",
  "Root sees all parts of the company together. Every other user sees only what their role needs, or the parts you choose.": "रूट कंपनी के सभी हिस्से एक साथ देखता है। बाकी उपयोगकर्ता केवल वही देखते हैं जो उनकी भूमिका को चाहिए, या जो हिस्से आप चुनें।", "Superadmin (root)": "सुपरएडमिन (रूट)", "Root": "रूट", "Gate guard": "गेट गार्ड", "Warehouse supervisor": "गोदाम पर्यवेक्षक", "Purchase desk": "खरीद डेस्क",
  "Accountant": "लेखाकार", "Finance manager": "वित्त प्रबंधक", "Transport manager": "परिवहन प्रबंधक", "Auditor": "लेखा परीक्षक", "Own choice": "अपनी पसंद", "Own choice of parts": "हिस्से खुद चुनें", "Truck company": "ट्रक कंपनी", "Distributor and warehouse": "वितरक और गोदाम", "Distributor": "वितरक", "Operations": "संचालन", "Releases payments": "भुगतान जारी करता है",
  "What may this user see?": "यह उपयोगकर्ता क्या देख सकता है?", "A role below root": "रूट के नीचे की भूमिका", "Sees and does only what the role needs": "केवल वही देखता और करता है जो भूमिका को चाहिए", "Everything (root)": "सब कुछ (रूट)", "All parts, the settings and the users": "सभी हिस्से, सेटिंग और उपयोगकर्ता", "This user's menu": "इस उपयोगकर्ता का मेनू", "Which parts": "कौन से हिस्से", "Payments": "भुगतान", "May release payments": "भुगतान जारी कर सकता है",
  // dashboard, steps, states
  "New purchase": "नई खरीद", "All purchases": "सभी खरीद", "Nothing waits for you": "आपके लिए कुछ बाकी नहीं", "Nothing waits for you.": "आपके लिए कुछ बाकी नहीं।", "At the gate now": "अभी गेट पर", "At the gate": "गेट पर", "On the way": "रास्ते में", "In progress": "जारी", "Finished": "पूरा", "On hold": "रोका गया", "Stopped": "रुका हुआ", "Waiting": "प्रतीक्षा में", "Done": "पूरा", "Failed": "विफल", "Not started": "शुरू नहीं", "Not known": "पता नहीं", "Need you": "आपकी ज़रूरत",
  "Go: goods may be received": "जाने दें: माल लिया जा सकता है", "Hold: papers are not in order": "रोकें: कागज़ ठीक नहीं हैं", "Go-ahead given: the truck may drive": "अनुमति दी गई: ट्रक चल सकता है", "Go-ahead given": "अनुमति दी गई", "Hold: no go-ahead": "रोकें: अनुमति नहीं", "Approve: invoice is in order": "मंज़ूर: बिल ठीक है", "Reject": "अस्वीकार", "Rejected": "अस्वीकृत", "Approved": "मंज़ूर", "Approve": "मंज़ूर करें",
  "In the books": "बही में दर्ज", "In the books, tax credit on hold": "बही में दर्ज, टैक्स क्रेडिट रुका है", "Confirm the entry": "प्रविष्टि की पुष्टि करें", "Paid": "भुगतान हो गया", "Paid (sandbox)": "भुगतान हो गया (सैंडबॉक्स)", "Paid automatically (sandbox)": "स्वतः भुगतान (सैंडबॉक्स)", "On its way to the bank": "बैंक के रास्ते में", "The bank sent the money back": "बैंक ने पैसा लौटा दिया", "Hold: do not pay": "रोकें: भुगतान न करें", "Approve the payment": "भुगतान मंज़ूर करें", "Not to be paid": "भुगतान नहीं करना",
  "Check its invoice": "इसके बिल की जाँच करें", "Put in the books": "बही में दर्ज करें", "Prepare the payment": "भुगतान तैयार करें", "Patram read": "पत्रम ने पढ़ा", "The program worked out": "प्रोग्राम ने निकाला", "Answer": "उत्तर", "Goods": "माल", "Transport": "परिवहन", "Payment": "भुगतान", "Total": "कुल", "Supplier": "आपूर्तिकर्ता", "Reason": "कारण", "Report": "रिपोर्ट", "Print": "प्रिंट", "Open": "खोलें", "All": "सभी", "Day": "दिन", "From": "से", "To": "तक", "Vehicle": "वाहन", "Result": "परिणाम", "Papers": "कागज़",
  "Upload": "अपलोड", "Choose files": "फ़ाइलें चुनें", "Ask": "पूछें", "Find": "खोजें", "Connect": "जोड़ें", "Try again": "फिर कोशिश करें", "Add": "जोड़ें", "This part is not available": "यह हिस्सा उपलब्ध नहीं है",
  "Ready to pay": "भुगतान के लिए तैयार",
  "In the outbox": "आउटबॉक्स में",
  "Ready for the next step": "अगले चरण के लिए तैयार",
  "Goods paid, transport open": "माल का भुगतान हुआ, परिवहन बाकी",
  "Agreed price missing": "तय कीमत नहीं है",
  "Waits for your approval": "आपकी मंज़ूरी की प्रतीक्षा में",
  "Review and pay": "देखें और भुगतान करें",
  "Supplier of goods": "माल का आपूर्तिकर्ता",
  "Transport company": "परिवहन कंपनी",
  "Not read": "पढ़ा नहीं गया",
  "Typed by a person": "किसी व्यक्ति ने लिखा",
  "No price": "कीमत नहीं",
  "Approve: invoice is in order (decided by a person)": "मंज़ूर: बिल ठीक है (व्यक्ति का फ़ैसला)",
  "Rejected (decided by a person)": "अस्वीकृत (व्यक्ति का फ़ैसला)",
  "Hold: papers are not in order (decided by a person)": "रोकें: कागज़ ठीक नहीं (व्यक्ति का फ़ैसला)",
  "Go: goods may be received (decided by a person)": "जाने दें: माल लिया जा सकता है (व्यक्ति का फ़ैसला)",
  "In the books, payment not prepared yet": "बही में दर्ज, भुगतान अभी तैयार नहीं",
  "Not sent": "नहीं भेजा",
  "E-way bill until": "ई-वे बिल की अंतिम तिथि",
  "Packages": "पैकेज",
  "The message": "संदेश",
  "Who was told": "किसे बताया गया",
  "Written by Patram; the program checked every number in it.": "पत्रम ने लिखा; प्रोग्राम ने हर संख्या जाँची।",
  "Arrived": "आ गया",
  "Approved: pay at the bank": "मंज़ूर: बैंक में भुगतान करें",
  "Send the payment": "भुगतान भेजें",
  "Tax credit on hold: confirm the entry": "टैक्स क्रेडिट रुका है: प्रविष्टि की पुष्टि करें",
  "No papers yet": "अभी कागज़ नहीं",
  "Vendor": "विक्रेता",
  "Trip": "यात्रा",
  "Papers in order": "कागज़ ठीक हैं",
  "Gate: Go: goods may be received": "गेट: जाने दें: माल लिया जा सकता है",
  "Gate": "गेट",
  "Check": "जाँच",
  "Books": "बही",
  "Pay goods": "माल का भुगतान",
  "Pay transport": "परिवहन का भुगतान",
  "Papers in": "कागज़ आए",
  "From mail, folder or phone": "ईमेल, फ़ोल्डर या फ़ोन से",
  "Do next": "अब क्या करें",
  "Do not pay": "भुगतान न करें",
  "Came in twice": "दो बार आया",
  "Price too high": "कीमत ज़्यादा है",
  "The invoice has an error": "बिल में ग़लती है",
  "Papers are not in order": "कागज़ ठीक नहीं हैं",
  "Look at the truck papers and decide": "ट्रक के कागज़ देखें और फ़ैसला करें",
  "Say what these papers are for": "बताएँ कि ये कागज़ किसलिए हैं",
  "Add to the books": "बही में जोड़ें",
  "Start the check of papers that came in": "आए हुए कागज़ों की जाँच शुरू करें",
  "Last day to pay": "भुगतान की अंतिम तिथि",
  "All payments": "सभी भुगतान",
  "Money of the company": "कंपनी का पैसा",
  "Details": "विवरण",
  "Owed to suppliers": "आपूर्तिकर्ताओं को देना है",
  "Customers owe": "ग्राहकों से लेना है",
  "Cash and bank": "नकद और बैंक",
  "Check the mail now": "अभी ईमेल देखें",
  "Find a truck, invoice or vendor, or ask your documents": "ट्रक, बिल या विक्रेता खोजें, या दस्तावेज़ों से पूछें",
  "Patram alone or with G2B?": "केवल पत्रम या G2B के साथ?",
  "All tests": "सभी जाँचें",
  "Alone": "अकेले",
  "With G2B": "G2B के साथ",
  "Right decisions about the trucks of the Playground": "Playground के ट्रकों पर सही फ़ैसले",
  "Send it to everybody again": "सबको फिर भेजें",
  "Table for Excel": "Excel के लिए तालिका",
  "Go-ahead": "अनुमति",
  "Flag: has an error": "ध्यान दें: ग़लती है",
  "Amount": "राशि",
  "Fits": "मेल खाता है",
  "tomorrow": "कल",
  "Sent": "भेजा गया",
  "Number": "संख्या",
  "Date": "तारीख",
  "Closed": "बंद",
  "Deliveries": "डिलीवरी",
  "Upload your PO": "अपना क्रय आदेश अपलोड करें",
  "Create a new PO": "नया क्रय आदेश बनाएँ",
  "Upload a contract": "अनुबंध अपलोड करें",
  "Use the sample papers of a phone": "फ़ोन के नमूना कागज़ लें",
  "Sample mailbox": "नमूना मेलबॉक्स",
  "No purchase paper": "खरीद का कागज़ नहीं",
  "Papers handed in at the gate": "गेट पर दिए गए कागज़",
  "Handed in at the gate by": "गेट पर देने वाले:",
  "Every truck that a camera or a phone photographed: Patram reads its number on the picture, the program finds its papers and compares them.": "गेट पर हर ट्रक: पत्रम फ़ोटो से उसका नंबर पढ़ता है, प्रोग्राम उसके कागज़ ढूँढकर मिलाता है।",
  "The papers of a truck agree: the owner, the driver, the gate and your purchase desk get a mail. Every trip keeps one ID until its payment.": "ट्रक के कागज़ मेल खाते हैं: मालिक, ड्राइवर, गेट और खरीद डेस्क को ईमेल जाता है। भुगतान तक हर यात्रा की एक ही ID रहती है।",
  "Do now": "अब करें",
  "What happened": "क्या हुआ",
  "Show the values": "मान दिखाएँ",
  "Show all steps": "सभी चरण दिखाएँ",
  "Questions about this purchase": "इस खरीद के बारे में प्रश्न",
  "Written by the program itself.": "प्रोग्राम ने स्वयं लिखा।",
  "Go: goods may be received.": "जाने दें: माल लिया जा सकता है।",
  "The invoice did not pass its check": "बिल जाँच में पास नहीं हुआ",
  "The last day to pay has passed": "भुगतान की अंतिम तिथि निकल गई"};
const PARTS_OF = [  // texts with a number or a name inside
  [/^(\d+) pages?$/, "$1 पन्ने"], [/^(\d+) wait$/, "$1 प्रतीक्षा में"], [/^(\d+) need you, (\d+) are on hold$/, "$1 को आपकी ज़रूरत, $2 रोके गए"], [/^Show (\d+)$/, "$1 दिखाएँ"], [/^All (\d+)$/, "सभी $1"], [/^On hold (\d+)$/, "रोके गए $1"], [/^Need you (\d+)$/, "आपकी ज़रूरत $1"], [/^Ready (\d+)$/, "तैयार $1"],
  [/^(\d+) days? late$/, "$1 दिन देर"], [/^in (\d+) days$/, "$1 दिन में"], [/^(\d+) of (\d+) values accepted$/, "$2 में से $1 मान स्वीकृत"], [/^(\d+) of (\d+) (?:trucks|invoices|bills) passed$/, "$2 में से $1 पास"], [/^(\d+) values? to confirm$/, "$1 मान की पुष्टि करनी है"],
  [/^(?:On hold at|Needs you at|Ready at) Gate$/, "चरण: गेट"], [/^(?:On hold at|Needs you at|Ready at) Check$/, "चरण: जाँच"], [/^(?:On hold at|Needs you at|Ready at) Books$/, "चरण: बही"], [/^(?:On hold at|Needs you at|Ready at) Pay goods$/, "चरण: माल का भुगतान"], [/^(?:On hold at|Needs you at|Ready at) Pay transport$/, "चरण: परिवहन का भुगतान"], [/^(?:On hold at|Needs you at|Ready at) Papers in$/, "चरण: कागज़ आए"],
  [/^(\d+) new$/, "$1 नए"], [/^, looked at ([\d:]+)$/, ", $1 पर देखा"], [/^Open (TX-\d+|PO-\d+)$/, "$1 खोलें"], [/^Truck ([A-Z0-9]+)$/, "ट्रक $1"],
  [/^Ready to submit\. Not brought: (.+)\. The truck waits until a person has decided\.$/, "जमा करने के लिए तैयार। नहीं लाया गया: $1। किसी के फ़ैसले तक ट्रक रुकेगा।"], [/^Missing: (.+)\. The truck waits until a person has decided$/, "नहीं है: $1। किसी के फ़ैसले तक ट्रक रुकेगा"]];

const TONGUE = {now: "en"};
try { TONGUE.now = localStorage.getItem("g2b-language") === "hi" ? "hi" : "en"; } catch { /* no memory in this browser */ }
function hindi(text) {
  const t = text.trim().replace(/\s+/g, " ");
  if (!t) return null;
  let to = Object.hasOwn(HINDI, t) ? HINDI[t] : null;
  if (!to) { const p = PARTS_OF.find(([r]) => r.test(t)); if (p) to = t.replace(p[0], p[1]).replace(/Tax invoice|E-way bill|Lorry receipt/g, x => HINDI[x]); }
  return to && text.match(/^\s*/)[0] + to + text.match(/\s*$/)[0];
}
function turned(node) {
  if (node.nodeType === 3) { const to = node.parentElement && !/^(SCRIPT|STYLE|TEXTAREA)$/.test(node.parentElement.tagName) && hindi(node.data); if (to && to !== node.data) node.data = to; return; }
  if (node.nodeType !== 1) return;
  for (const a of ["aria-label", "placeholder", "title"]) { const to = node.hasAttribute(a) && hindi(node.getAttribute(a)); if (to) node.setAttribute(a, to); }
  node.childNodes.forEach(turned);
}
function tongue() {  // the switch; it stands on the first page and in the menu
  const set = to => () => { try { localStorage.setItem("g2b-language", to); } catch { /* counts for this page only */ } if (/^#\/(new|gate|manual|trucks)/.test(location.hash) && typeof HANDED !== "undefined" && HANDED.rows && HANDED.rows.some(r => r.file)) return toast("Submit or remove the documents first: a change of language loads the page again"); location.reload(); };
  return el("div", {class: "tongue", role: "group", "aria-label": "Language"}, [["en", "English"], ["hi", "हिन्दी"]].map(([k, t]) => el("button", {type: "button", lang: k, class: k === TONGUE.now ? "" : "quiet", "aria-pressed": String(k === TONGUE.now), onclick: set(k)}, t)));
}
if (TONGUE.now === "hi") {
  document.documentElement.lang = "hi";
  turned(document.body);
  new MutationObserver(list => list.forEach(m => m.type === "characterData" ? turned(m.target) : m.addedNodes.forEach(turned))).observe(document.body, {subtree: true, childList: true, characterData: true});
}
