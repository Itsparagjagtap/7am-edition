"""Rule-based signals: junk filter, content-type hints, section + exam tagging (en/hi/mr).

Used (a) as hints passed to the LLM and (b) as the complete classifier in offline mode.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlsplit

# ----------------------------------------------------------------------------- matching


@dataclass(frozen=True)
class KW:
    """Keyword set. ASCII terms use word boundaries; Devanagari terms use substring match."""

    ascii_re: re.Pattern | None
    native: tuple[str, ...]

    def hits(self, text: str) -> list[str]:
        found = []
        if self.ascii_re is not None:
            found.extend(m.group(0) for m in self.ascii_re.finditer(text))
        found.extend(t for t in self.native if t in text)
        return found


def kw(*terms: str) -> KW:
    ascii_terms = [t for t in terms if t.isascii()]
    native = tuple(t for t in terms if not t.isascii())
    rx = None
    if ascii_terms:
        alts = sorted({re.escape(t.lower()) for t in ascii_terms}, key=len, reverse=True)
        rx = re.compile(r"(?<![a-z0-9])(?:" + "|".join(alts) + r")(?![a-z0-9])")
    return KW(rx, native)


# ----------------------------------------------------------------------------- junk / routine

JUNK_URL = re.compile(
    r"/(web-?stories|visualstories|visual-stories|photos?|photo-?gallery|photogallery|gallery|galleries|"
    r"videos?|video-news|slideshows?|podcasts?|live-?tv|astrology|horoscope|rashifal|rashi-bhavishya|"
    r"jyotish|panchang|quiz|puzzles?|crossword|games|lottery|shorts|reels)(/|$|-)",
    re.I,
)
JUNK_TITLE = kw(
    "horoscope", "rashifal", "panchang", "tarot", "lucky number", "lucky colour", "lucky color", "wordle",
    "crossword", "quiz", "web story", "in pics", "in pictures", "photos:", "watch video", "numerology",
    "राशिफल", "राशीभविष्य", "राशिभविष्य", "पंचांग", "आजचे राशी", "आज का राशि", "शुभ मुहूर्त", "टैरो", "अंक ज्योतिष",
    "लकी नंबर", "भविष्यफल", "वेब स्टोरी", "फोटो गैलरी",
    # topic / section index pages that some papers list among their news ("latest news about X")
    "news in hindi", "points table", "की सबसे ताजा खबर", "सबसे ताजा खबर", "की ताजा खबर", "ताजा खबरें",
    "latest news, ", "ताज्या बातम्या, ",
)


def _fold(text: str) -> str:
    """Lower-case and drop the Devanagari nukta, so "ताज़ा" (either Unicode form) matches "ताजा"."""
    return unicodedata.normalize("NFD", text.lower()).replace("़", "")
ROUTINE_TITLE = kw(
    "gold price today", "gold rate today", "silver rate today", "petrol diesel price", "petrol and diesel prices",
    "lottery result", "stock market live", "share market live", "sensex today", "live updates", "live blog",
    "top news", "news wrap", "morning news", "evening news", "news headlines", "breaking news live",
    "weather today", "today's weather", "bulletin", "weather update", "weather forecast tomorrow",
    "कल का मौसम", "आज का मौसम", "मौसम अपडेट", "हवामान अंदाज", "आजचे हवामान", "उद्याचे हवामान",
    "लाइव", "लाईव्ह", "ताज्या बातम्या", "बुलेटिन", "सोने का भाव", "सोन्याचा भाव", "पेट्रोल-डीजल", "टॉप न्यूज", "महत्त्वाच्या बातम्या",
)


def is_junk(url: str, title: str) -> bool:
    path = urlsplit(url).path
    return bool(JUNK_URL.search(path)) or bool(JUNK_TITLE.hits(_fold(title)))


def is_routine(title: str) -> bool:
    return bool(ROUTINE_TITLE.hits(title.lower()))


# ----------------------------------------------------------------------------- content type

CT_URL = [
    (re.compile(r"/(editorials?|sampadakiya|agralekh|agralekha)(/|-|$)", re.I), "Editorial"),
    (re.compile(r"/(explained|explainers?|explain|knowledge|samjhiye)(/|-|$)", re.I), "Explainer"),
    (re.compile(r"/(interviews?|mulakhat|baatcheet|in-conversation)(/|-|$)", re.I), "Interview"),
    (re.compile(r"/(analysis|vishleshan|deep-dive|big-story|news-analysis)(/|-|$)", re.I), "Analysis"),
    (re.compile(r"/(opinions?|op-?eds?|columns?|columnists?|blogs?|comment|lead|views|vichar|lekh|"
                r"guest-column|letters?)(/|-|$)", re.I), "Opinion"),
]
CT_TITLE = [
    (kw("editorial", "संपादकीय", "अग्रलेख"), "Editorial"),
    (kw("explained", "explainer", "decoded", "what is", "what are", "how does", "why is", "faq", "क्या है",
        "समझिए", "जानिए क्या", "म्हणजे काय", "समजून घ्या", "सविस्तर"), "Explainer"),
    (kw("interview", "in conversation", "q&a", "exclusive chat", "इंटरव्यू", "साक्षात्कार", "खास बातचीत",
        "मुलाखत"), "Interview"),
    (kw("analysis", "विश्लेषण", "deep dive"), "Analysis"),
    (kw("opinion", "column", "blog", "op-ed", "ब्लॉग", "नजरिया", "राय:", "मत:", "दृष्टिकोन", "लेख:"), "Opinion"),
]


def content_type_hint(url: str, title: str, categories: list[str]) -> str | None:
    path = urlsplit(url).path
    for rx, label in CT_URL:
        if rx.search(path):
            return label
    cats = " ".join(categories).lower()
    for kws, label in CT_TITLE:
        if kws.hits(cats):
            return label
    t = title.lower()
    for kws, label in CT_TITLE:
        hits = kws.hits(t)
        # "what is" style triggers are weak; require them near the start of the headline
        if hits and (label != "Explainer" or any(t.find(h) <= 12 for h in hits)):
            return label
    return None


# ----------------------------------------------------------------------------- sections

SECTION_URL = [
    ("Sports", r"sports?|cricket|football|hockey|tennis|olympics?|ipl|khel|krida|kheljagat"),
    ("Entertainment", r"entertainment|bollywood|hollywood|tollywood|movies?|cinema|celebrity|tv|ott|web-series|"
                      r"music|manoranjan|filmy|television|bigg-boss"),
    ("Business", r"business|companies|company|markets?|stocks?|ipo|industry|startups?|mutual-funds?|"
                 r"personal-finance|money|corporate|auto|automobile|vyapar|udyog|arthjagat"),
    ("Economy", r"economy|economic|budget|tax|gst|banking|arthvyavastha|arthavyavastha"),
    ("World", r"world|international|videsh|global|world-news|us-news|asia|abroad|duniya|antarrashtriya"),
    ("Science & Tech", r"technology|tech|science|gadgets?|mobiles?|space|isro|tech-news|vigyan|tantradnyan"),
    ("Environment", r"environment|climate|wildlife|pollution|paryavaran"),
    ("Health", r"health|fitness|wellness|swasthya|arogya|healthcare"),
    ("Education", r"education|jobs?|careers?|exams?|results?|board-exams?|shiksha|shikshan|naukri"),
    ("Politics", r"politics|elections?|political-pulse|rajniti|rajkaran|nivadnuk|chunav|assembly-elections"),
    ("Maharashtra", r"maharashtra|mumbai|pune|nagpur|nashik|thane|aurangabad|chhatrapati-sambhajinagar|"
                    r"kolhapur|solapur|nanded|amravati|akola|satara|sangli|ahmednagar|ahilyanagar|jalgaon|"
                    r"latur|beed|marathwada|vidarbha|konkan|navi-mumbai|palghar|raigad|ratnagiri|sindhudurg|"
                    r"dhule|nandurbar|wardha|yavatmal|chandrapur|gadchiroli|bhandara|gondia|parbhani|hingoli|"
                    r"jalna|dharashiv|osmanabad|buldhana|washim|pimpri-chinchwad"),
    ("City/Local", r"city|cities|local|delhi|bengaluru|bangalore|hyderabad|chennai|kolkata|lucknow|patna|"
                   r"jaipur|bhopal|indore|ahmedabad|chandigarh|noida|gurugram|gurgaon|guwahati|srinagar|jammu|"
                   r"bhubaneswar|ranchi|raipur|goa|kanpur|varanasi|prayagraj|agra|meerut|dehradun|shimla|"
                   r"ludhiana|amritsar|surat|vadodara|kochi|thiruvananthapuram|visakhapatnam|madurai|mysuru|"
                   r"shillong|imphal|panaji|nagar|district|zila|jilha|shahar|metro"),
]
SECTION_URL_RE = [(label, re.compile(rf"/(?:{pat})(?:/|-news/|$)", re.I)) for label, pat in SECTION_URL]

SECTION_KW: dict[str, KW] = {
    "Politics": kw(
        "bjp", "congress", "aap", "shiv sena", "ncp", "tmc", "dmk", "election", "elections", "poll", "polls",
        "minister", "mla", "mlas", "lok sabha", "rajya sabha", "parliament", "assembly", "chief minister",
        "opposition", "campaign", "rahul gandhi", "amit shah", "pm modi", "narendra modi", "kharge", "bypoll",
        "manifesto", "cabinet", "coalition", "alliance",
        "भाजपा", "बीजेपी", "कांग्रेस", "चुनाव", "मंत्री", "विधायक", "सांसद", "संसद", "विधानसभा", "लोकसभा",
        "राज्यसभा", "मुख्यमंत्री", "विपक्ष", "राहुल गांधी", "अमित शाह", "भाजप", "काँग्रेस", "निवडणूक", "आमदार",
        "खासदार", "विरोधी पक्ष", "शिवसेना", "राष्ट्रवादी", "मंत्रिमंडळ", "प्रचार", "उमेदवार", "प्रत्याशी"),
    "Economy": kw(
        "rbi", "inflation", "gdp", "repo rate", "economy", "economic", "fiscal", "budget", "gst", "rupee",
        "exports", "imports", "trade deficit", "cpi", "wpi", "iip", "growth rate", "monetary policy",
        "forex reserves", "tax", "income tax", "finance ministry", "nirmala sitharaman", "fdi", "unemployment",
        "आरबीआई", "महंगाई", "जीडीपी", "अर्थव्यवस्था", "बजट", "जीएसटी", "रुपया", "निर्यात", "आयात", "रिजर्व बैंक",
        "रिझर्व्ह बँक", "महागाई", "अर्थसंकल्प", "विकास दर", "आयकर", "बेरोजगारी"),
    "Business": kw(
        "sensex", "nifty", "shares", "stock", "stocks", "ipo", "profit", "revenue", "quarterly", "q1", "q2",
        "q3", "q4", "startup", "merger", "acquisition", "market cap", "tata", "reliance", "adani", "infosys",
        "sebi", "investors", "earnings", "brokerage", "mutual fund", "crore deal", "funding",
        "सेंसेक्स", "निफ्टी", "शेयर", "कंपनी", "मुनाफा", "आईपीओ", "सेन्सेक्स", "शेअर", "नफा", "गुंतवणूक", "निवेश"),
    "World": kw(
        "china", "pakistan", "russia", "ukraine", "israel", "gaza", "iran", "trump", "united nations", "nato",
        "bangladesh", "nepal", "sri lanka", "europe", "britain", "white house", "washington", "beijing",
        "kremlin", "putin", "xi jinping", "hamas", "taliban", "afghanistan", "canada", "japan", "g7",
        "अमेरिका", "चीन", "पाकिस्तान", "रूस", "यूक्रेन", "इजरायल", "ईरान", "ट्रंप", "संयुक्त राष्ट्र",
        "बांग्लादेश", "रशिया", "युक्रेन", "इस्रायल", "इराण", "ट्रम्प", "बांगलादेश", "पुतिन", "नेपाळ", "नेपाल"),
    "Sports": kw(
        "cricket", "ipl", "t20", "odi", "test match", "wicket", "wickets", "football", "hockey", "tennis",
        "olympic", "olympics", "medal", "tournament", "world cup", "kohli", "rohit sharma", "bcci", "fifa",
        "chess", "badminton", "wrestling", "athlete", "century", "innings", "grand slam", "kabaddi",
        "क्रिकेट", "टी20", "विकेट", "फुटबॉल", "हॉकी", "ओलंपिक", "पदक", "विश्व कप", "ऑलिम्पिक", "विश्वचषक",
        "शतक", "कबड्डी", "बुद्धिबळ", "शतरंज"),
    "Science & Tech": kw(
        "isro", "nasa", "satellite", "rocket", "artificial intelligence", "ai", "chip", "semiconductor",
        "smartphone", "technology", "science", "scientists", "research", "quantum", "5g", "6g", "cyber",
        "spacex", "openai", "google", "apple", "iphone", "android", "gaganyaan", "chandrayaan",
        "इसरो", "उपग्रह", "रॉकेट", "वैज्ञानिक", "तकनीक", "एआई", "इस्रो", "शास्त्रज्ञ", "तंत्रज्ञान", "विज्ञान",
        "स्मार्टफोन"),
    "Environment": kw(
        "climate", "pollution", "aqi", "air quality", "forest", "wildlife", "tiger", "leopard", "emission",
        "emissions", "carbon", "biodiversity", "wetland", "glacier", "heatwave", "cop30", "cop31", "species",
        "conservation", "mangrove", "elephant", "environment", "net zero", "renewable",
        "प्रदूषण", "जलवायु", "बाघ", "तेंदुआ", "पर्यावरण", "हवामान बदल", "वाघ", "बिबट्या", "जंगल", "वन्यजीव",
        "हवा गुणवत्ता"),
    "Health": kw(
        "health", "hospital", "doctor", "doctors", "disease", "virus", "vaccine", "cancer", "dengue", "malaria",
        "covid", "tuberculosis", "aiims", "patients", "medical", "outbreak", "diabetes", "who",
        "स्वास्थ्य", "अस्पताल", "डॉक्टर", "बीमारी", "वायरस", "कैंसर", "डेंगू", "आरोग्य", "रुग्णालय", "आजार",
        "लस", "कर्करोग", "डेंग्यू", "रुग्ण", "मरीज"),
    "Education": kw(
        "school", "schools", "university", "college", "students", "exam", "exams", "neet", "jee", "cbse",
        "ugc", "nep", "education", "admission", "recruitment", "syllabus", "board exam", "teachers", "upsc",
        "mpsc", "result",
        "स्कूल", "विश्वविद्यालय", "छात्र", "परीक्षा", "शिक्षा", "शाळा", "विद्यापीठ", "विद्यार्थी", "शिक्षण",
        "भरती", "भर्ती", "प्रवेश", "निकाल"),
    "Entertainment": kw(
        "film", "movie", "actor", "actress", "bollywood", "box office", "trailer", "web series", "ott",
        "netflix", "song", "singer", "celebrity", "bigg boss", "shah rukh", "salman khan", "director",
        "फिल्म", "अभिनेता", "अभिनेत्री", "बॉलीवुड", "बॉक्स ऑफिस", "चित्रपट", "मालिका", "बिग बॉस", "गायक",
        "सिनेमा", "ट्रेलर"),
}
MAHARASHTRA_KW = kw(
    "maharashtra", "mumbai", "pune", "nagpur", "nashik", "thane", "aurangabad", "sambhajinagar", "kolhapur",
    "solapur", "fadnavis", "eknath shinde", "ajit pawar", "sharad pawar", "uddhav", "thackeray", "bmc",
    "mahayuti", "maha vikas aghadi", "marathwada", "vidarbha", "konkan", "mantralaya", "ladki bahin",
    "महाराष्ट्र", "मुंबई", "पुणे", "नागपुर", "नागपूर", "नाशिक", "ठाणे", "कोल्हापूर", "फडणवीस", "शिंदे",
    "पवार", "ठाकरे", "उद्धव", "महायुती", "मराठवाडा", "विदर्भ", "कोकण", "मंत्रालय", "लाडकी बहीण", "सोलापूर",
    "संभाजीनगर", "महाविकास आघाडी", "मराठा",
)
CRIME_KW = kw(
    "murder", "murdered", "killed", "arrested", "arrest", "rape", "raped", "robbery", "theft", "stabbed",
    "kidnap", "kidnapped", "accident", "crash", "body found", "suicide", "molested", "assault", "gang", "shot dead",
    "fraud", "scam", "police", "fir", "dacoity", "chain snatching",
    "हत्या", "गिरफ्तार", "बलात्कार", "चोरी", "हादसा", "दुर्घटना", "खून", "अटक", "अपघात", "आत्महत्या",
    "मृतदेह", "लूट", "अपहरण", "पोलिसांनी", "पुलिस ने", "गुन्हा दाखल", "फसवणूक", "धोखाधड़ी", "छेड़छाड़",
)


def _text(title: str, snippet: str, categories: list[str]) -> str:
    return " ".join([title, snippet, " ".join(categories)]).lower()


def section_for(url: str, title: str, snippet: str = "", categories: list[str] | None = None) -> str:
    categories = categories or []
    path = urlsplit(url).path.lower()
    url_section = next((label for label, rx in SECTION_URL_RE if rx.search(path)), None)
    text = _text(title, snippet, categories)
    title_l = title.lower()
    scores = {label: len(k.hits(text)) + 2 * len(k.hits(title_l)) for label, k in SECTION_KW.items()}
    if url_section in ("Sports", "Entertainment"):
        # a cricketer joining a party is politics, whatever folder the paper filed it in
        if len(SECTION_KW["Politics"].hits(title_l)) >= 2 and scores["Politics"] > scores[url_section]:
            return "Politics"
        return url_section
    for strong in ("Sports", "Entertainment"):
        if scores[strong] >= 4 and scores[strong] >= max(scores.values()):
            return strong
    if url_section == "Maharashtra" or MAHARASHTRA_KW.hits(text):
        if url_section in ("Business", "World") or scores["World"] >= 4:
            return url_section or "World"
        return "Maharashtra"
    if url_section:
        return url_section
    crime = len(CRIME_KW.hits(text)) + len(CRIME_KW.hits(title_l))
    best_label, best = max(scores.items(), key=lambda kv: kv[1])
    if crime >= 2 and crime >= best:
        return "City/Local"
    if best >= 2:
        return best_label
    return "Other"


# ----------------------------------------------------------------------------- exam relevance

SUBJECT_KW: dict[str, KW] = {
    "Polity": kw(
        "supreme court", "high court", "constitution", "constitutional", "parliament", "bill", "amendment",
        "ordinance", "governor", "election commission", "eci", "delimitation", "judiciary", "cji",
        "fundamental rights", "federalism", "panchayat", "lokpal", "cag", "speaker", "collegium", "verdict",
        "pil", "president murmu", "president droupadi murmu", "article 370", "article 356", "one nation one election",
        "anti-defection", "tribunal", "uniform civil code", "census", "caste census", "waqf",
        "सुप्रीम कोर्ट", "उच्चतम न्यायालय", "हाईकोर्ट", "उच्च न्यायालय", "संविधान", "विधेयक", "अधिनियम",
        "संशोधन", "राज्यपाल", "चुनाव आयोग", "सर्वोच्च न्यायालय", "निवडणूक आयोग", "न्यायालयाने", "राष्ट्रपती",
        "राष्ट्रपति", "परिसीमन", "जनगणना"),
    "Economy": kw(
        "rbi", "repo rate", "inflation", "gdp", "fiscal deficit", "current account", "cpi", "wpi", "iip",
        "gst collection", "gst council", "monetary policy", "sebi", "union budget", "forex reserves", "msme",
        "fdi", "disinvestment", "niti aayog", "finance commission", "pmi", "core sector", "trade deficit",
        "economic survey", "rupee", "exports", "unemployment rate", "periodic labour force", "plfs", "imf",
        "world bank", "free trade agreement", "tariff", "tariffs", "credit rating", "bond yield", "npa",
        "आरबीआई", "रेपो दर", "रेपो रेट", "महंगाई दर", "जीडीपी", "राजकोषीय घाटा", "जीएसटी परिषद", "मौद्रिक नीति",
        "विदेशी मुद्रा भंडार", "रिझर्व्ह बँक", "महागाई दर", "वित्त आयोग", "नीति आयोग", "विकास दर", "टैरिफ"),
    "Environment": kw(
        "climate change", "cop30", "cop31", "unfccc", "emission", "emissions", "net zero", "biodiversity",
        "species", "tiger reserve", "national park", "sanctuary", "wetland", "ramsar", "pollution", "aqi",
        "forest cover", "mangrove", "coral", "iucn", "endangered", "green hydrogen", "renewable energy",
        "solar", "heatwave", "glacier", "wildlife", "conservation", "ozone", "plastic ban", "carbon",
        "जलवायु परिवर्तन", "प्रदूषण", "जैव विविधता", "बाघ अभयारण्य", "अभयारण्य", "हवामान बदल", "जैवविविधता",
        "व्याघ्र प्रकल्प", "वन्यजीव", "हरित"),
    "Geography": kw(
        "monsoon", "imd", "cyclone", "earthquake", "landslide", "glacial lake", "volcano", "el nino",
        "la nina", "drought", "flood", "floods", "western disturbance", "tsunami", "cloudburst",
        "मानसून", "चक्रवात", "भूकंप", "भूस्खलन", "मान्सून", "चक्रीवादळ", "दरड", "दुष्काळ", "महापूर", "बाढ़",
        "सूखा", "हवामान विभाग", "मौसम विभाग"),
    "History & Culture": kw(
        "unesco", "heritage", "archaeological", "asi", "excavation", "inscription", "gi tag",
        "classical language", "freedom fighter", "jayanti", "birth anniversary", "death anniversary",
        "intangible cultural", "world heritage", "fort", "temple architecture", "manuscript",
        "विरासत", "पुरातत्व", "यूनेस्को", "जयंती", "वारसा", "पुरातत्त्व", "युनेस्को", "किल्ला", "किल्ले",
        "शिलालेख", "स्वातंत्र्यसैनिक", "पुण्यतिथी", "अभिजात भाषा"),
    "Science & Tech": kw(
        "isro", "drdo", "satellite", "gaganyaan", "chandrayaan", "aditya-l1", "pslv", "gslv", "lvm3", "nasa",
        "quantum", "semiconductor", "artificial intelligence", "vaccine", "genome", "nuclear", "supercomputer",
        "6g", "space station", "spadex", "nisar", "gene", "crispr", "ai mission", "indiaai", "data protection",
        "इसरो", "उपग्रह", "गगनयान", "चंद्रयान", "इस्रो", "सेमीकंडक्टर", "कृत्रिम बुद्धिमत्ता", "अंतरिक्ष", "अवकाश"),
    "International Relations": kw(
        "bilateral", "summit", "g20", "brics", "sco", "quad", "asean", "unga", "unsc", "treaty", "mou",
        "foreign minister", "jaishankar", "external affairs", "diplomatic", "ambassador", "saarc", "bimstec",
        "trade agreement", "fta", "imec", "foreign secretary", "state visit", "joint statement", "high commission",
        "द्विपक्षीय", "शिखर सम्मेलन", "विदेश मंत्री", "समझौता", "शिखर परिषद", "परराष्ट्र मंत्री", "करार",
        "जयशंकर", "राजनयिक"),
    "Security": kw(
        "army", "navy", "air force", "iaf", "defence", "defense", "missile", "terror", "terrorist", "terrorists",
        "naxal", "maoist", "lac", "loc", "infiltration", "bsf", "crpf", "military exercise", "insurgency",
        "cyber attack", "nia", "agniveer", "warship", "fighter jet", "drone attack",
        "सेना", "नौसेना", "वायुसेना", "रक्षा मंत्रालय", "मिसाइल", "आतंकी", "नक्सल", "लष्कर", "नौदल",
        "हवाई दल", "संरक्षण", "क्षेपणास्त्र", "दहशतवादी", "नक्षल", "जवान"),
    "Social Issues": kw(
        "women", "gender", "child", "children", "malnutrition", "poverty", "literacy", "reservation", "caste",
        "tribal", "disability", "elderly", "migrant", "gig workers", "manual scavenging", "sex ratio",
        "population", "anganwadi", "dowry", "child marriage", "farmers", "farmer", "msp",
        "महिला", "गरीबी", "आरक्षण", "जाति", "आदिवासी", "किसान", "बालक", "गरिबी", "जात", "मराठा आरक्षण",
        "शेतकरी", "कुपोषण", "बालविवाह", "हमीभाव"),
    "Government Schemes": kw(
        "scheme", "yojana", "yojna", "abhiyan", "pm-kisan", "pm kisan", "ayushman", "jan dhan", "ujjwala",
        "mgnrega", "pmay", "swachh", "jal jeevan", "ladki bahin", "launched", "initiative", "portal",
        "mission", "programme", "policy",
        "योजना", "अभियान", "मिशन", "लाडकी बहीण", "धोरण", "नीति"),
}
GOVERNANCE_KW = kw(
    "government", "cabinet", "scheme", "policy", "district", "collector", "governor", "chief minister",
    "assembly", "budget", "council", "municipal", "zilla parishad",
    "सरकार", "मंत्रिमंडळ", "योजना", "धोरण", "जिल्हा", "जिल्हाधिकारी", "राज्यपाल", "मुख्यमंत्री",
    "विधानसभा", "अर्थसंकल्प", "महापालिका", "जिल्हा परिषद", "शासन", "निर्णय",
)
MAJOR_SPORT_KW = kw(
    "olympic", "olympics", "asian games", "commonwealth games", "paralympic", "world championship",
    "chess olympiad", "world cup final", "khelo india", "national sports",
    "ओलंपिक", "ऑलिम्पिक", "एशियाई खेल", "आशियाई क्रीडा", "पैरालंपिक", "विश्व चैंपियनशिप",
)
GS_PAPER = {
    "Polity": "GS-II", "International Relations": "GS-II", "Government Schemes": "GS-II",
    "Social Issues": "GS-I/II", "Economy": "GS-III", "Environment": "GS-III", "Science & Tech": "GS-III",
    "Security": "GS-III", "Geography": "GS-I", "History & Culture": "GS-I", "Maharashtra GK": "MPSC GS",
}
# weaker triggers that need corroboration
WEAK_SUBJECT_TERMS = {"launched", "initiative", "portal", "mission", "programme", "policy", "women", "child",
                      "children", "farmers", "farmer", "verdict", "bill", "speaker", "army", "pollution",
                      "solar", "carbon", "wildlife", "rupee", "exports", "nuclear", "gene", "summit", "fort",
                      "dowry", "imd", "flood", "floods", "defence", "defense", "tariff", "tariffs",
                      "मिशन", "नीति", "धोरण", "महिला", "किसान", "शेतकरी", "जवान", "सेना", "संरक्षण", "अभियान",
                      "करार", "समझौता", "योजना", "विधेयक", "जात", "जाति", "किल्ला"}
# Signs of routine political manoeuvring (meetings, letters, jibes) rather than syllabus content.
POLITICAL_DRAMA_KW = kw(
    "meets", "meeting", "slams", "attacks", "hits out", "jibe", "dig at", "rebuffs", "urges", "letter",
    "whip", "poster", "rally", "roadshow", "seat-sharing", "seat sharing", "ghosting", "emotional", "traitor",
    "apology", "legacy", "rift", "infighting", "war of words", "big claim", "masterstroke", "setback", "jolt",
    "woo", "persuade", "snub", "u-turn", "spat", "row", "blames", "taunts", "phone calls", "poll strategy",
    "मुलाकात", "चिट्ठी", "निशाना", "पलटवार", "हमला बोला", "तंज", "मनाने", "दांव", "खेला", "माफी", "गद्दार",
    "झटका", "रार", "दरार", "बेनतीजा", "फोन कॉल", "कोशिश नाकाम", "आखिरी कोशिश",
    "भेट", "पत्र", "टीका", "हल्लाबोल", "डाव", "मास्टरस्ट्रोक", "धक्का", "मनधरणी", "आवाहन", "व्हीप", "भावनिक",
    "तीळपापड", "कार्यक्रम करण्याचा", "मोर्चेबांधणी", "उबाठा",
)
GENERIC_GOVERNANCE = {"सरकार", "निर्णय", "शासन", "government", "council"}


def exam_for(url: str, title: str, snippet: str, categories: list[str], section: str,
             content_type: str, source_name: str = "") -> dict:
    text = _text(title, snippet, categories)
    title_l = title.lower()
    is_pib = "pib" in source_name.lower() or "pib.gov.in" in url
    not_relevant = {"relevant": False, "exams": [], "subject": None, "level": None, "why": ""}

    if section == "Entertainment" or is_junk(url, title) or is_routine(title):
        return not_relevant
    if section == "Sports" and not MAJOR_SPORT_KW.hits(text):
        return not_relevant
    crime = len(CRIME_KW.hits(text))

    scores: dict[str, float] = {}
    matched: dict[str, list[str]] = {}
    for subject, k in SUBJECT_KW.items():
        hits_text = k.hits(text)
        hits_title = k.hits(title_l)
        score = 0.0
        for h in hits_text:
            score += 0.5 if h in WEAK_SUBJECT_TERMS else 1.0
        for h in hits_title:
            score += 0.5 if h in WEAK_SUBJECT_TERMS else 1.0
        if score:
            scores[subject] = score
            matched[subject] = hits_title or hits_text

    maha = bool(MAHARASHTRA_KW.hits(text))
    gov_hits = [h for h in GOVERNANCE_KW.hits(text) if h not in GENERIC_GOVERNANCE]
    if MAHARASHTRA_KW.hits(title_l) and gov_hits and crime == 0:
        scores["Maharashtra GK"] = scores.get("Maharashtra GK", 0) + 1.5 + 0.5 * len(set(gov_hits))
        matched.setdefault("Maharashtra GK", gov_hits)

    if not scores:
        if is_pib:
            scores["Government Schemes"], matched["Government Schemes"] = 2.0, ["official release"]
        else:
            return not_relevant
    subject, score = max(scores.items(), key=lambda kv: kv[1])
    threshold = 1.5 if content_type in ("Editorial", "Explainer", "Analysis") or is_pib else 2.0
    if crime >= 2 and subject not in ("Security", "Polity"):
        return not_relevant
    if CRIME_KW.hits(title_l) and subject != "Security":
        return not_relevant  # accidents / arrests: a governor's condolence doesn't make it Polity
    if subject == "Geography" and SECTION_KW["Politics"].hits(title_l):
        return not_relevant  # "political earthquake" is a metaphor
    if score < threshold:
        return not_relevant
    # Routine politics: a party/leader manoeuvre that merely mentions a bill is not syllabus content,
    # unless the headline itself carries two distinct syllabus terms.
    drama = POLITICAL_DRAMA_KW.hits(title_l)
    if drama and section in ("Politics", "Maharashtra", "Other") and subject in (
            "Polity", "Maharashtra GK", "Social Issues", "Government Schemes"):
        title_terms = {h for k in SUBJECT_KW.values() for h in k.hits(title_l) if h not in WEAK_SUBJECT_TERMS}
        if len(title_terms) < 2:
            return not_relevant

    if content_type in ("Editorial", "Opinion", "Analysis"):
        level = "Mains"
    elif content_type == "Explainer":
        level = "Both"
    elif subject in ("Polity", "Economy", "International Relations", "Social Issues", "Security", "Maharashtra GK"):
        level = "Both"
    else:
        level = "Prelims"
    exams = ["MPSC"] if subject == "Maharashtra GK" else (["UPSC", "MPSC"] if not maha else ["MPSC", "UPSC"])
    key_term = (matched.get(subject) or [subject])[0]
    why = f"Mentions “{key_term}” — {subject} ({GS_PAPER.get(subject, 'GS')})."
    return {"relevant": True, "exams": exams, "subject": subject, "level": level, "why": why}
