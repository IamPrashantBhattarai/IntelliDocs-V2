"""Nepali templates for the query router: Devanagari ("ne") and romanized ("rom").

Same labelling guideline as make_dataset.py. The important contrast is between general
questions about a document type (नागरिकता भनेको के हो? -> freewill) and questions about
the user's own document (मेरो नागरिकता नम्बर कति हो? -> text_retrieval).
"""

# --------------------------------------------------------------------------- Devanagari
SLOTS_NE = {
    "doc": [
        "नागरिकता", "नागरिकता प्रमाणपत्र", "राहदानी", "पासपोर्ट", "लाइसेन्स", "सवारी चालक अनुमतिपत्र",
        "राष्ट्रिय परिचयपत्र", "मतदाता परिचयपत्र", "प्यान कार्ड", "एसईई मार्कसिट", "लब्धाङ्कपत्र",
        "ट्रान्सक्रिप्ट", "चारित्रिक प्रमाणपत्र", "जन्मदर्ता प्रमाणपत्र", "विवाहदर्ता प्रमाणपत्र",
        "बीमा पोलिसी", "बैंक स्टेटमेन्ट", "बिजुलीको बिल", "खानेपानीको बिल", "इन्टरनेटको बिल",
        "घरभाडा सम्झौता", "लालपुर्जा", "जग्गाधनी प्रमाणपत्र", "ब्लुबुक", "तलब पर्ची", "नियुक्तिपत्र",
        "अनुभवको प्रमाणपत्र", "करचुक्ता प्रमाणपत्र", "खोप कार्ड", "मेडिकल रिपोर्ट", "ल्याब रिपोर्ट",
        "प्रवेशपत्र", "विद्यार्थी परिचयपत्र", "भिसा", "बायोडाटा", "रसिद", "वारेन्टी कार्ड",
        "passport", "PAN card", "license", "marksheet", "citizenship", "bluebook",
    ],
    "owner": [
        "मेरो", "मेरो", "मेरो", "मेरो", "आमाको", "बुबाको", "दिदीको", "बहिनीको", "दाइको", "भाइको",
        "श्रीमतीको", "श्रीमानको", "छोराको", "छोरीको", "हाम्रो", "हजुरबुबाको", "रामको", "सीताको",
    ],
    "field": [
        "जन्ममिति", "नागरिकता नम्बर", "पासपोर्ट नम्बर", "म्याद सकिने मिति", "जारी मिति", "जारी जिल्ला",
        "स्थायी ठेगाना", "बुबाको नाम", "आमाको नाम", "हजुरबुबाको नाम", "लाइसेन्स नम्बर", "रक्त समूह",
        "जीपीए", "कुल प्राप्ताङ्क", "सिम्बोल नम्बर", "दर्ता नम्बर", "पोलिसी नम्बर", "प्रिमियम रकम",
        "खाता नम्बर", "बाँकी रकम", "तिर्नुपर्ने रकम", "कित्ता नम्बर", "जग्गाको क्षेत्रफल", "गाडी नम्बर",
        "इन्जिन नम्बर", "नवीकरण मिति", "तलब", "रोल नम्बर", "बिल नम्बर", "जम्मा रकम", "प्यान नम्बर",
        "वडा नम्बर", "expiry date", "issue date", "date of birth",
    ],
    "place": [
        "पोखरा", "काठमाडौं", "लुम्बिनी", "चितवन", "विराटनगर", "धरान", "इलाम", "मुस्ताङ", "नगरकोट",
        "रारा ताल", "भक्तपुर", "कलेज", "अफिस", "विवाह", "तिहार", "पिकनिक", "जनकपुर",
    ],
    "scene": [
        "मन्दिर", "हिमाल", "ताल", "हिउँ", "सूर्यास्त", "कुकुर", "बिरालो", "जन्मदिनको केक", "रातो गाडी",
        "मोटरसाइकल", "नदी", "पुल", "स्तूप", "रूख", "झरना", "खेलिरहेका बच्चा", "फूल",
    ],
    "year": ["२०७५", "२०७८", "२०८०", "२०८१", "गत वर्ष", "यो वर्ष", "२०२३", "2024"],
    "topic": [
        "प्रकाश संश्लेषण", "ब्ल्याक होल", "कृत्रिम बुद्धिमत्ता", "मुद्रास्फीति", "नेपालको संविधान",
        "जलवायु परिवर्तन", "सेयर बजार", "योग", "हिमालय", "क्रिकेट", "जलचक्र", "लोकतन्त्र", "इन्टरनेट",
        "प्यान नम्बर", "राहदानी", "नागरिकता", "बीमा", "जीपीए", "दशैं", "कम्प्युटर", "लालपुर्जा",
    ],
    "task": [
        "एउटा कथा लेख", "चुट्किला सुनाऊ", "बिदाको निवेदन लेख", "चिया बनाउने तरिका भन",
        "राम्रो किताब सिफारिस गर", "पोखरा घुम्ने योजना बनाऊ", "२३ लाई १७ ले गुणन गर",
        "साथीलाई जन्मदिनको शुभकामना लेख", "पढ्न हौसला देऊ", "यो वाक्य अंग्रेजीमा अनुवाद गर",
        "क्याफेको लागि नाम सुझाऊ", "मुनामदनको सारांश भन",
    ],
}
TEMPLATES_NE = {
    "image_retrieval": [
        "{owner} {doc} देखाऊ", "{owner} {doc} देखाउनुहोस्", "{owner} {doc}को फोटो देखाऊ",
        "{owner} {doc}को फोटो खोजिदेऊ", "{owner} {doc} खोलिदेऊ", "{owner} {doc}को फोटो पठाऊ",
        "{owner} {doc}को स्क्यान कपी देऊ", "{owner} {doc} हेर्न मन लाग्यो", "मलाई {owner} {doc}को फोटो चाहियो",
        "{owner} {doc}को अगाडिको भाग देखाऊ", "{owner} {doc}को पछाडिको भाग देखाउनुहोस्",
        "{owner} {doc}को तस्बिर कहाँ छ?", "{owner} {doc} प्रिन्ट गर्नु छ, फाइल देऊ", "{doc}को फोटो",
        "{owner} {doc} निकालिदेऊ", "{doc}को प्रतिलिपि चाहियो", "{owner} {doc}को इमेज देऊ",
        "{owner} {doc} देखाउन सक्छौ?", "{year}को {doc}को फोटो देखाऊ", "{owner} {doc}को पीडीएफ देऊ",
        "{place}का फोटोहरू देखाऊ", "{place}मा खिचेको फोटो खोज", "{scene} भएको फोटो देखाऊ",
        "{scene}को तस्बिर खोज्नुहोस्", "{year}मा {place}मा खिचेका तस्बिरहरू", "{scene} देखिने फोटो छ?",
        "{place}को यात्राका सबै फोटो देखाऊ", "मेरा सबै कागजातका फोटो देखाऊ", "भर्खरै अपलोड गरेको फोटो खोल",
        "{owner} {doc} show गर", "{owner} {doc} को photo देऊ", "{scene} सँगको मेरो फोटो देखाऊ",
    ],
    "text_retrieval": [
        "{owner} {field} कति हो?", "{owner} {field} के हो?", "{field} कति हो?", "{field} के हो?",
        "{owner} {doc}मा {field} के लेखिएको छ?", "{owner} {doc}को {field} भन", "{doc}मा भएको {field} बताऊ",
        "{doc} अनुसार {field} के हो?", "{owner} {doc}को म्याद कहिले सकिन्छ?", "{owner} {doc} कहिले जारी भएको हो?",
        "{owner} {doc} कुन जिल्लाबाट जारी भयो?", "{owner} {doc} अझै मान्य छ?", "{owner} {doc}मा के के लेखिएको छ?",
        "{owner} {doc}को सारांश देऊ", "{owner} {doc}को मुख्य बुँदा के के हुन्?", "{owner} {doc} छोटकरीमा बुझाऊ",
        "{owner} {doc}मा कसको नाम छ?", "{owner} {doc}मा रकम कति छ?", "{owner} {doc}बाट {field} निकाल",
        "{year}को {doc}मा {field} कति थियो?", "मैले {doc}मा कति तिरेको छु?", "{owner} {field} बिर्सें, कागजात हेरेर भन",
        "कुन कागजातमा {field} छ?", "{owner} {doc} कसले जारी गरेको हो?", "{doc}मा उल्लेख भएको {field} पढेर सुनाऊ",
        "सूचनामा अन्तिम मिति कहिले भनिएको छ?", "अपलोड गरेको सूचनामा के लेखिएको छ?", "{owner} {doc}को {field}?",
        "{owner} {doc} ma {field} कति छ?", "{owner} {field} थाहा छ?", "{owner} {doc}मा {field} सही छ कि छैन हेर",
        "{owner} {doc}को विवरण भन",
    ],
    "freewill": [
        "{topic} भनेको के हो?", "{topic}को बारेमा बताऊ", "{topic} सजिलो भाषामा बुझाऊ", "{topic} किन महत्त्वपूर्ण छ?",
        "{topic}ले कसरी काम गर्छ?", "{topic}को फाइदा के के हुन्?", "{topic}बारे पाँच तथ्य भन", "{task}",
        "कृपया {task}", "मलाई {topic} सिकाऊ", "{topic}को परिभाषा देऊ", "{topic}को इतिहास के हो?",
        "{doc} कसरी बनाउने?", "{doc} बनाउन के के कागजात चाहिन्छ?", "{doc} हरायो भने के गर्ने?",
        "{doc} नवीकरण गर्ने प्रक्रिया के हो?", "नेपालमा {doc} बनाउन कति खर्च लाग्छ?", "{doc} किन चाहिन्छ?",
        "{doc} भनेको के हो?", "{doc}को काम के हो?", "{place} घुम्न कहिले जाँदा राम्रो?", "{place}को बारेमा निबन्ध लेख",
        "{place} कहाँ पर्छ?", "नमस्ते", "नमस्कार, सन्चै हुनुहुन्छ?", "तिमीलाई कस्तो छ?", "धन्यवाद", "शुभ प्रभात",
        "तिमी को हौ?", "नमस्ते, {task}", "आज मौसम कस्तो छ?", "नेपालको प्रधानमन्त्री को हुन्?",
        "मुनामदन कसले लेखेको हो?", "नेपालमा कति जिल्ला छन्?", "भोलि बिदा हो?", "{topic} र {topic} मा के फरक छ?",
        "{scene}को बारेमा कविता लेख",
    ],
}

# --------------------------------------------------------------------------- romanized
SLOTS_ROM = {
    "doc": [
        "nagarikta", "nagrikta", "citizenship", "passport", "rahadani", "license", "driving license",
        "rastriya parichaya patra", "national id", "voter card", "pan card", "SEE marksheet", "marksheet",
        "transcript", "character certificate", "janma darta", "bibaha darta", "insurance policy", "bima",
        "bank statement", "bijuli ko bill", "pani ko bill", "internet ko bill", "ghar bhada samjhauta",
        "rent agreement", "lalpurja", "bluebook", "salary slip", "offer letter", "experience letter",
        "khop card", "medical report", "lab report", "admit card", "student id", "visa", "receipt",
    ],
    "owner": [
        "mero", "mero", "mero", "mero", "aama ko", "buwa ko", "baba ko", "didi ko", "bahini ko", "dai ko",
        "bhai ko", "shrimati ko", "shriman ko", "chora ko", "chori ko", "hamro", "ram ko", "sita ko",
    ],
    "field": [
        "janma miti", "nagarikta number", "passport number", "expiry date", "issue date", "jari miti",
        "jari jilla", "sthayi thegana", "address", "buwa ko naam", "aama ko naam", "license number",
        "blood group", "GPA", "total marks", "symbol number", "darta number", "policy number", "khata number",
        "baki rakam", "tirnu parne rakam", "kitta number", "jagga ko area", "gadi number", "engine number",
        "talab", "roll number", "bill number", "jamma rakam", "pan number", "wada number",
    ],
    "place": [
        "pokhara", "kathmandu", "lumbini", "chitwan", "biratnagar", "dharan", "ilam", "mustang", "nagarkot",
        "rara", "bhaktapur", "college", "office", "bihe", "tihar", "picnic", "janakpur",
    ],
    "scene": [
        "mandir", "himal", "taal", "hiu", "sunset", "kukur", "biralo", "birthday cake", "rato gadi", "bike",
        "nadi", "pul", "stupa", "rukh", "jharna", "phool",
    ],
    "year": ["2075", "2078", "2080", "2081", "gata barsa", "yo barsa", "2023", "2024"],
    "topic": [
        "photosynthesis", "black hole", "machine learning", "inflation", "nepal ko sambidhan",
        "climate change", "share market", "yoga", "himalaya", "cricket", "loktantra", "internet",
        "pan number", "rahadani", "nagarikta", "bima", "GPA", "dashain", "computer", "lalpurja",
    ],
    "task": [
        "euta katha lekha", "chutkila sunau", "bida ko nibedan lekha", "chiya banaune tarika bhana",
        "ramro kitab suggest gara", "pokhara ghumne plan banau", "23 lai 17 le guna gara",
        "sathi lai birthday wish lekha", "padhna motivate gara", "yo english ma translate gara",
    ],
}
TEMPLATES_ROM = {
    "image_retrieval": [
        "{owner} {doc} dekhau", "{owner} {doc} dekhaunus na", "{owner} {doc} ko photo pathau",
        "{owner} {doc} ko photo khojdeu", "{owner} {doc} kholdeu", "{owner} {doc} ko scan copy deu",
        "{owner} {doc} herna man lagyo", "malai {owner} {doc} ko photo chahiyo", "{doc} ko photo cha?",
        "{owner} {doc} ko agadi ko side dekhau", "{owner} {doc} ko file deu print garna",
        "{owner} {doc} nikaldeu", "{owner} {doc} ko pdf pathau na", "{place} ko photo dekhau",
        "{place} ma khicheko photo khoja", "{scene} bhayeko photo dekhau", "{scene} ko tasbir khoja",
        "{year} ma {place} ma khicheko photo haru", "mero sabai document ko photo dekhau",
        "bharkhar upload gareko photo khola", "{owner} {doc} show gara na", "{scene} dekhine photo cha?",
    ],
    "text_retrieval": [
        "{owner} {field} kati ho?", "{owner} {field} k ho?", "{field} kati ho?", "{field} k ho",
        "{owner} {doc} ma {field} k lekheko cha?", "{owner} {doc} ko {field} bhana", "{doc} anusar {field} k ho?",
        "{owner} {doc} ko myad kahile sakincha?", "{owner} {doc} kahile jari bhayeko ho?",
        "{owner} {doc} kun jilla bata jari bhayo?", "{owner} {doc} ajhai valid cha?", "{owner} {doc} ma k k lekheko cha?",
        "{owner} {doc} ko saransha deu", "{owner} {doc} chotkari ma bujhau", "{owner} {doc} ma kasko naam cha?",
        "{owner} {doc} ma kati paisa lekheko cha?", "{owner} {field} birse, document herera bhana",
        "kun document ma {field} cha?", "{owner} {doc} kasle jari gareko ho?", "suchana ma antim miti kahile bhaneko cha?",
        "{year} ko {doc} ma {field} kati thiyo?", "{owner} {doc} bata {field} nikala",
    ],
    "freewill": [
        "{topic} bhaneko k ho?", "{topic} ko barema bhana", "{topic} sajilo bhasa ma bujhau", "{topic} kina important cha?",
        "{topic} le kasari kaam garcha?", "{topic} ko faida k k hun?", "{task}", "please {task}",
        "malai {topic} sikau", "{doc} kasari banaune?", "{doc} banauna k k document chahincha?",
        "{doc} harayo bhane k garne?", "{doc} renew garne process k ho?", "{doc} banauna kati kharcha lagcha?",
        "{doc} bhaneko k ho?", "{doc} kina chahincha?", "{place} ghumna kahile janu ramro?", "{place} kaha parcha?",
        "namaskar, sanchai hunuhuncha?", "timi lai kasto cha?", "dhanyabad", "subha prabhat", "timi ko hau?",
        "aaja mausam kasto cha?", "nepal ko pradhanmantri ko ho?", "nepal ma kati jilla chan?",
        "{topic} ra {topic} ma k farak cha?", "hello, {task}",
    ],
}
