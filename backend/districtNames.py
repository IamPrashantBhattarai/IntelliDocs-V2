"""The 77 districts of Nepal, and fixing small OCR mistakes in their names."""
import re

# English name -> Nepali name
DISTRICTS = {
    # Koshi
    "Taplejung": "ताप्लेजुङ", "Panchthar": "पाँचथर", "Ilam": "इलाम", "Jhapa": "झापा", "Morang": "मोरङ",
    "Sunsari": "सुनसरी", "Dhankuta": "धनकुटा", "Terhathum": "तेह्रथुम", "Sankhuwasabha": "संखुवासभा",
    "Bhojpur": "भोजपुर", "Solukhumbu": "सोलुखुम्बु", "Okhaldhunga": "ओखलढुङ्गा", "Khotang": "खोटाङ",
    "Udayapur": "उदयपुर",
    # Madhesh
    "Saptari": "सप्तरी", "Siraha": "सिराहा", "Dhanusha": "धनुषा", "Mahottari": "महोत्तरी",
    "Sarlahi": "सर्लाही", "Rautahat": "रौतहट", "Bara": "बारा", "Parsa": "पर्सा",
    # Bagmati
    "Sindhuli": "सिन्धुली", "Ramechhap": "रामेछाप", "Dolakha": "दोलखा", "Sindhupalchok": "सिन्धुपाल्चोक",
    "Kavrepalanchok": "काभ्रेपलाञ्चोक", "Lalitpur": "ललितपुर", "Bhaktapur": "भक्तपुर",
    "Kathmandu": "काठमाडौं", "Nuwakot": "नुवाकोट", "Rasuwa": "रसुवा", "Dhading": "धादिङ",
    "Makwanpur": "मकवानपुर", "Chitwan": "चितवन",
    # Gandaki
    "Gorkha": "गोरखा", "Lamjung": "लमजुङ", "Tanahun": "तनहुँ", "Syangja": "स्याङ्जा", "Kaski": "कास्की",
    "Manang": "मनाङ", "Mustang": "मुस्ताङ", "Myagdi": "म्याग्दी", "Parbat": "पर्वत", "Baglung": "बागलुङ",
    "Nawalpur": "नवलपुर",
    # Lumbini
    "Parasi": "परासी", "Rupandehi": "रुपन्देही", "Kapilvastu": "कपिलवस्तु", "Palpa": "पाल्पा",
    "Arghakhanchi": "अर्घाखाँची", "Gulmi": "गुल्मी", "Rukum East": "रुकुम पूर्व", "Rolpa": "रोल्पा",
    "Pyuthan": "प्युठान", "Dang": "दाङ", "Banke": "बाँके", "Bardiya": "बर्दिया",
    # Karnali
    "Rukum West": "रुकुम पश्चिम", "Salyan": "सल्यान", "Dolpa": "डोल्पा", "Humla": "हुम्ला",
    "Jumla": "जुम्ला", "Kalikot": "कालिकोट", "Mugu": "मुगु", "Surkhet": "सुर्खेत", "Dailekh": "दैलेख",
    "Jajarkot": "जाजरकोट",
    # Sudurpashchim
    "Bajura": "बाजुरा", "Bajhang": "बझाङ", "Darchula": "दार्चुला", "Baitadi": "बैतडी",
    "Dadeldhura": "डडेल्धुरा", "Doti": "डोटी", "Achham": "अछाम", "Kailali": "कैलाली",
    "Kanchanpur": "कञ्चनपुर",
}
assert len(DISTRICTS) == 77

# Old districts and other common spellings. They are correct as printed, so they are never changed.
ALSO_CORRECT = {
    "Nawalparasi", "Rukum", "Kavre", "Chitawan", "Tanahu", "Terathum", "Tehrathum", "Dhanusa", "Makawanpur",
    "Sindhupalchowk", "Kapilbastu", "Kabhrepalanchok", "Kavrepalanchowk", "Udaypur", "Nawalparasi East", "Nawalparasi West",
    "नवलपरासी", "रुकुम", "काभ्रे", "काठमाण्डौ", "काठमाडौँ", "काठमान्डौ", "तनहु", "मकवानपूर", "कपिलबस्तु", "स्याङ्गजा",
    "सिन्धुपाल्चोक", "धनुषाधाम", "गुल्मि", "कैलालि", "डडेलधुरा", "मोरंग", "लमजुंग", "बाग्लुङ", "मुस्तांग", "खोटांग",
}
NAMES = [*DISTRICTS, *DISTRICTS.values()]
# A name is only corrected right after one of these words, so a person called "Dan" stays "Dan".
LABELS = ("district", "जिल्ला", "कार्यालय")
_WORD = re.compile(r"^([^\w\u0900-\u097f]*)(.*?)([^\w\u0900-\u097f]*)$")


def edit_distance(a, b):
    """How many letters must be added, removed or replaced to turn a into b."""
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, start=1):
        current = [i]
        for j, y in enumerate(b, start=1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


def is_label(word):
    """True for "District:" and "जिल्ला:", also with one wrong letter ("Distrlct:")."""
    # OCR often reads the colon after a Nepali word as the similar Nepali sign ः.
    if not word.endswith((":", "ः", ",", ".", ";")):
        return False
    word = word.lower().strip(":ः,.;")
    return any(edit_distance(word, label) <= 1 for label in LABELS)


def find_district(text):
    """The district that was meant, or None if no name, or more than one name, is close enough."""
    if any(text.lower() == name.lower() for name in ALSO_CORRECT):
        return None
    distances = sorted((edit_distance(text.lower(), name.lower()), name) for name in NAMES)
    (best, name), (second, _) = distances[:2]
    allowed = max(1, len(name) // 4)  # one wrong letter in a short name, three in Sindhupalchok
    return name if best <= allowed and best < second else None


def correct_districts(text):
    """Fix district names that follow a label. Everything else in the text stays the same."""
    lines = []
    for line in text.split("\n"):
        words = line.split(" ")
        for i in range(1, len(words)):
            if not is_label(words[i - 1]):
                continue
            for count in (2, 1):  # two words first, for "Rukum East"
                before, printed, after = _WORD.match(" ".join(words[i:i + count])).groups()
                name = find_district(printed)
                if name and name.count(" ") == printed.count(" "):
                    name = name.upper() if printed.isupper() else name
                    words[i:i + count] = (before + name + after).split(" ")
                    break
        lines.append(" ".join(words))
    return "\n".join(lines)
