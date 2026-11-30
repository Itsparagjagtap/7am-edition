import type { Tri } from "./i18n";

/**
 * Places a reader can pick on the "My City" page.
 *  en      tokens trusted anywhere (URL sections, headline words, URL slug)
 *  sec     extra tokens trusted only as a URL *section* (/kalyan/…), because as plain words they're ambiguous
 *  native  Devanagari spellings found at the start of a word in the headline (incl. common Marathi forms
 *          like पुण्यात / नागपुरात). Names that are also ordinary words (वाई, भंडारा, गया, कोटा, सूरत…) are
 *          deliberately left out.
 */
export interface City {
  id: string;
  label: Tri;
  group: "mh" | "in";
  en: string[];
  sec?: string[];
  native: string[];
}

const c = (id: string, group: "mh" | "in", en: string, hi: string, mr: string, tokens: string[], native: string[],
           sec: string[] = []): City => ({ id, group, label: { en, hi, mr }, en: tokens, native, sec });

export const CITIES: City[] = [
  // ---- Maharashtra: every district (Mumbai city + suburban together), plus Navi Mumbai
  c("mumbai", "mh", "Mumbai", "मुंबई", "मुंबई", ["mumbai", "bombay"], ["मुंबई", "मुम्बई"],
    ["andheri", "borivali", "dadar", "bandra", "kurla", "ghatkopar", "malad", "goregaon", "chembur", "worli", "colaba"]),
  c("navi-mumbai", "mh", "Navi Mumbai", "नवी मुंबई", "नवी मुंबई", ["vashi", "kharghar", "panvel", "airoli", "nerul", "ulwe", "taloja"],
    ["नवी मुंबई", "पनवेल", "खारघर"]),
  c("thane", "mh", "Thane", "ठाणे", "ठाणे", ["thane", "dombivli", "bhiwandi", "ulhasnagar", "ambernath", "badlapur", "bhayandar"],
    ["ठाणे", "ठाण्या", "डोंबिवली", "भिवंडी", "उल्हासनगर", "अंबरनाथ", "बदलापूर", "बदलापुर", "भाईंदर"], ["kalyan"]),
  c("palghar", "mh", "Palghar", "पालघर", "पालघर", ["palghar", "vasai", "virar", "boisar", "dahanu"], ["पालघर", "वसई", "विरार", "बोईसर", "डहाणू"],
    ["vasaivirar"]),
  c("raigad", "mh", "Raigad", "रायगढ़", "रायगड", ["raigad", "alibag", "alibaug", "khopoli", "karjat"], ["रायगड", "अलिबाग", "खोपोली"]),
  c("ratnagiri", "mh", "Ratnagiri", "रत्नागिरी", "रत्नागिरी", ["ratnagiri", "chiplun", "dapoli"], ["रत्नागिरी", "चिपळूण", "दापोली"]),
  c("sindhudurg", "mh", "Sindhudurg", "सिंधुदुर्ग", "सिंधुदुर्ग", ["sindhudurg", "kudal", "sawantwadi", "malvan", "kankavli"],
    ["सिंधुदुर्ग", "कुडाळ", "सावंतवाडी", "मालवण", "कणकवली"]),
  c("pune", "mh", "Pune", "पुणे", "पुणे", ["pune", "pimpri", "chinchwad", "pcmc", "baramati", "hinjewadi", "hadapsar", "lonavala",
    "junnar", "shirur", "indapur", "daund", "maval"],
    ["पुणे", "पुण्यात", "पुण्यातील", "पुण्याच्या", "पिंपरी", "चिंचवड", "बारामती", "लोणावळा", "जुन्नर", "शिरूर", "इंदापूर", "दौंड"]),
  // "Karad" is also a common surname (e.g. in Beed news), so only its URL section counts
  c("satara", "mh", "Satara", "सतारा", "सातारा", ["satara", "phaltan", "mahabaleshwar"],
    ["सातारा", "साताऱ्या", "फलटण", "महाबळेश्वर"], ["wai", "karad"]),
  c("sangli", "mh", "Sangli", "सांगली", "सांगली", ["sangli", "miraj"], ["सांगली", "मिरज"]),
  c("kolhapur", "mh", "Kolhapur", "कोल्हापुर", "कोल्हापूर", ["kolhapur", "ichalkaranji"], ["कोल्हापूर", "कोल्हापुर", "इचलकरंजी"]),
  c("solapur", "mh", "Solapur", "सोलापुर", "सोलापूर", ["solapur", "sholapur", "pandharpur", "barshi", "akkalkot"],
    ["सोलापूर", "सोलापुर", "पंढरपूर", "पंढरपुर", "बार्शी", "अक्कलकोट"]),
  c("ahilyanagar", "mh", "Ahilyanagar", "अहिल्यानगर", "अहिल्यानगर", ["ahilyanagar", "ahmednagar", "ahmadnagar", "shirdi", "sangamner",
    "kopargaon", "shrirampur"], ["अहिल्यानगर", "अहमदनगर", "शिर्डी", "संगमनेर", "कोपरगाव", "श्रीरामपूर"]),
  c("nashik", "mh", "Nashik", "नासिक", "नाशिक", ["nashik", "nasik", "malegaon", "sinnar", "niphad", "igatpuri"],
    ["नाशिक", "नासिक", "मालेगाव", "मालेगांव", "सिन्नर", "निफाड", "इगतपुरी"]),
  c("dhule", "mh", "Dhule", "धुले", "धुळे", ["dhule", "shirpur"], ["धुळे", "धुळ्या", "शिरपूर"]),
  c("nandurbar", "mh", "Nandurbar", "नंदुरबार", "नंदुरबार", ["nandurbar"], ["नंदुरबार"]),
  c("jalgaon", "mh", "Jalgaon", "जलगांव", "जळगाव", ["jalgaon", "bhusawal", "chalisgaon"], ["जळगाव", "जलगांव", "जलगाँव", "भुसावळ", "चाळीसगाव"]),
  c("sambhajinagar", "mh", "Chh. Sambhajinagar", "छत्रपति संभाजीनगर", "छत्रपती संभाजीनगर", ["sambhajinagar", "aurangabad", "paithan",
    "vaijapur"], ["संभाजीनगर", "औरंगाबाद", "पैठण", "वैजापूर"]),
  c("jalna", "mh", "Jalna", "जालना", "जालना", ["jalna"], ["जालना", "जालन्या"]),
  c("beed", "mh", "Beed", "बीड", "बीड", ["beed", "parli", "ambajogai", "majalgaon"], ["बीड", "परळी", "अंबाजोगाई", "माजलगाव"]),
  c("dharashiv", "mh", "Dharashiv", "धाराशिव", "धाराशिव", ["dharashiv", "osmanabad", "tuljapur"], ["धाराशिव", "उस्मानाबाद", "तुळजापूर"]),
  c("latur", "mh", "Latur", "लातूर", "लातूर", ["latur", "udgir", "nilanga"], ["लातूर", "लातुर", "उदगीर", "निलंगा"]),
  c("nanded", "mh", "Nanded", "नांदेड़", "नांदेड", ["nanded"], ["नांदेड"]),
  c("parbhani", "mh", "Parbhani", "परभणी", "परभणी", ["parbhani"], ["परभणी"]),
  c("hingoli", "mh", "Hingoli", "हिंगोली", "हिंगोली", ["hingoli"], ["हिंगोली"]),
  c("buldhana", "mh", "Buldhana", "बुलढाणा", "बुलढाणा", ["buldhana", "buldana", "khamgaon", "malkapur"],
    ["बुलढाणा", "बुलढाण्या", "बुलडाणा", "खामगाव", "मलकापूर"]),
  c("akola", "mh", "Akola", "अकोला", "अकोला", ["akola"], ["अकोला", "अकोल्या"]),
  c("washim", "mh", "Washim", "वाशिम", "वाशिम", ["washim"], ["वाशिम", "वाशीम"]),
  c("amravati", "mh", "Amravati", "अमरावती", "अमरावती", ["amravati", "achalpur"], ["अमरावती", "अचलपूर"]),
  c("yavatmal", "mh", "Yavatmal", "यवतमाल", "यवतमाळ", ["yavatmal", "pusad"], ["यवतमाळ", "यवतमाल", "पुसद"]),
  c("wardha", "mh", "Wardha", "वर्धा", "वर्धा", ["wardha", "hinganghat"], ["वर्ध्या", "हिंगणघाट"]),
  c("nagpur", "mh", "Nagpur", "नागपुर", "नागपूर", ["nagpur", "kamptee"], ["नागपूर", "नागपुर", "कामठी"]),
  // "bhandara" is also a religious feast (very common in Hindi local news), so only its URL section counts
  c("bhandara", "mh", "Bhandara", "भंडारा", "भंडारा", ["tumsar"], ["तुमसर"], ["bhandara"]),
  c("gondia", "mh", "Gondia", "गोंदिया", "गोंदिया", ["gondia", "gondiya"], ["गोंदिया"]),
  c("chandrapur", "mh", "Chandrapur", "चंद्रपुर", "चंद्रपूर", ["chandrapur", "ballarpur", "warora"], ["चंद्रपूर", "चंद्रपुर", "बल्लारपूर", "वरोरा"]),
  c("gadchiroli", "mh", "Gadchiroli", "गढ़चिरौली", "गडचिरोली", ["gadchiroli"], ["गडचिरोली", "गढ़चिरौली"]),

  // ---- Other cities in India
  c("delhi", "in", "Delhi NCR", "दिल्ली-एनसीआर", "दिल्ली-एनसीआर", ["delhi", "noida", "gurugram", "gurgaon", "ghaziabad", "faridabad"],
    ["दिल्ली", "नोएडा", "गुरुग्राम", "गाजियाबाद", "गाज़ियाबाद", "फरीदाबाद"]),
  c("bengaluru", "in", "Bengaluru", "बेंगलुरु", "बंगळुरू", ["bengaluru", "bangalore"], ["बेंगलुरु", "बेंगलुरू", "बंगळुरू", "बेंगलूरु"]),
  c("hyderabad", "in", "Hyderabad", "हैदराबाद", "हैदराबाद", ["hyderabad", "secunderabad"], ["हैदराबाद"]),
  c("chennai", "in", "Chennai", "चेन्नई", "चेन्नई", ["chennai"], ["चेन्नई"]),
  c("kolkata", "in", "Kolkata", "कोलकाता", "कोलकाता", ["kolkata", "calcutta", "howrah"], ["कोलकाता", "हावड़ा"]),
  c("ahmedabad", "in", "Ahmedabad", "अहमदाबाद", "अहमदाबाद", ["ahmedabad", "gandhinagar"], ["अहमदाबाद", "गांधीनगर"]),
  c("surat", "in", "Surat", "सूरत", "सुरत", ["surat"], []),
  c("vadodara", "in", "Vadodara", "वडोदरा", "वडोदरा", ["vadodara", "baroda"], ["वडोदरा"]),
  c("goa", "in", "Goa", "गोवा", "गोवा", ["goa", "panaji", "panjim", "margao", "mapusa"], ["गोवा", "पणजी", "मडगाव", "म्हापसा"]),
  c("lucknow", "in", "Lucknow", "लखनऊ", "लखनौ", ["lucknow"], ["लखनऊ", "लखनौ"]),
  c("kanpur", "in", "Kanpur", "कानपुर", "कानपूर", ["kanpur"], ["कानपुर"]),
  c("varanasi", "in", "Varanasi", "वाराणसी", "वाराणसी", ["varanasi", "banaras", "benaras"], ["वाराणसी", "बनारस"]),
  c("prayagraj", "in", "Prayagraj", "प्रयागराज", "प्रयागराज", ["prayagraj", "allahabad"], ["प्रयागराज", "इलाहाबाद"]),
  c("agra", "in", "Agra", "आगरा", "आग्रा", ["agra"], ["आगरा"]),
  c("meerut", "in", "Meerut", "मेरठ", "मेरठ", ["meerut"], ["मेरठ"]),
  c("gorakhpur", "in", "Gorakhpur", "गोरखपुर", "गोरखपूर", ["gorakhpur"], ["गोरखपुर"]),
  c("bareilly", "in", "Bareilly", "बरेली", "बरेली", ["bareilly"], ["बरेली"]),
  c("patna", "in", "Patna", "पटना", "पाटणा", ["patna"], ["पटना"]),
  c("muzaffarpur", "in", "Muzaffarpur", "मुजफ्फरपुर", "मुजफ्फरपूर", ["muzaffarpur"], ["मुजफ्फरपुर", "मुज़फ़्फ़रपुर"]),
  c("bhagalpur", "in", "Bhagalpur", "भागलपुर", "भागलपूर", ["bhagalpur"], ["भागलपुर"]),
  c("ranchi", "in", "Ranchi", "रांची", "रांची", ["ranchi"], ["रांची", "राँची"]),
  c("jamshedpur", "in", "Jamshedpur", "जमशेदपुर", "जमशेदपूर", ["jamshedpur"], ["जमशेदपुर"]),
  c("dhanbad", "in", "Dhanbad", "धनबाद", "धनबाद", ["dhanbad"], ["धनबाद"]),
  c("bhopal", "in", "Bhopal", "भोपाल", "भोपाळ", ["bhopal"], ["भोपाल", "भोपाळ"]),
  c("indore", "in", "Indore", "इंदौर", "इंदूर", ["indore"], ["इंदौर", "इंदूर"]),
  c("jabalpur", "in", "Jabalpur", "जबलपुर", "जबलपूर", ["jabalpur"], ["जबलपुर"]),
  c("gwalior", "in", "Gwalior", "ग्वालियर", "ग्वाल्हेर", ["gwalior"], ["ग्वालियर", "ग्वाल्हेर"]),
  c("ujjain", "in", "Ujjain", "उज्जैन", "उज्जैन", ["ujjain"], ["उज्जैन"]),
  c("raipur", "in", "Raipur", "रायपुर", "रायपूर", ["raipur"], ["रायपुर"]),
  c("jaipur", "in", "Jaipur", "जयपुर", "जयपूर", ["jaipur"], ["जयपुर", "जयपूर"]),
  c("jodhpur", "in", "Jodhpur", "जोधपुर", "जोधपूर", ["jodhpur"], ["जोधपुर"]),
  c("udaipur", "in", "Udaipur", "उदयपुर", "उदयपूर", ["udaipur"], ["उदयपुर"]),
  c("kota", "in", "Kota", "कोटा", "कोटा", [], [], ["kota"]),
  c("ajmer", "in", "Ajmer", "अजमेर", "अजमेर", ["ajmer"], ["अजमेर"]),
  c("bikaner", "in", "Bikaner", "बीकानेर", "बिकानेर", ["bikaner"], ["बीकानेर"]),
  c("chandigarh", "in", "Chandigarh", "चंडीगढ़", "चंदीगड", ["chandigarh", "mohali", "panchkula"], ["चंडीगढ़", "चंदीगड", "मोहाली"]),
  c("ludhiana", "in", "Ludhiana", "लुधियाना", "लुधियाना", ["ludhiana"], ["लुधियाना"]),
  c("amritsar", "in", "Amritsar", "अमृतसर", "अमृतसर", ["amritsar"], ["अमृतसर"]),
  c("dehradun", "in", "Dehradun", "देहरादून", "देहरादून", ["dehradun"], ["देहरादून"]),
  c("shimla", "in", "Shimla", "शिमला", "शिमला", ["shimla"], ["शिमला"]),
  c("jk", "in", "Jammu & Kashmir", "जम्मू-कश्मीर", "जम्मू-काश्मीर", ["jammu", "srinagar", "kashmir"], ["जम्मू", "श्रीनगर", "कश्मीर", "काश्मीर"]),
  c("bhubaneswar", "in", "Bhubaneswar", "भुवनेश्वर", "भुवनेश्वर", ["bhubaneswar", "bhubaneshwar", "cuttack"], ["भुवनेश्वर"]),
  c("guwahati", "in", "Guwahati", "गुवाहाटी", "गुवाहाटी", ["guwahati"], ["गुवाहाटी"]),
  c("kochi", "in", "Kochi", "कोच्चि", "कोची", ["kochi", "cochin", "ernakulam"], ["कोच्चि"]),
  c("thiruvananthapuram", "in", "Thiruvananthapuram", "तिरुवनंतपुरम", "तिरुवनंतपुरम", ["thiruvananthapuram", "trivandrum"],
    ["तिरुवनंतपुरम"]),
  c("visakhapatnam", "in", "Visakhapatnam", "विशाखापत्तनम", "विशाखापट्टणम", ["visakhapatnam", "vizag"], ["विशाखापत्तनम"]),
  c("mysuru", "in", "Mysuru", "मैसूरु", "म्हैसूर", ["mysuru", "mysore"], ["मैसूरु", "मैसूर", "म्हैसूर"]),
];

const TOKEN: Map<string, string> = new Map();
const SECTION_TOKEN: Map<string, string> = new Map();
const GROUP: Map<string, "mh" | "in"> = new Map();
for (const city of CITIES) {
  GROUP.set(city.id, city.group);
  for (const t of city.en) TOKEN.set(t, city.id);
  for (const t of [...city.en, ...(city.sec ?? [])]) SECTION_TOKEN.set(t, city.id);
}
const DEVANAGARI = /[ऀ-ॿ]/;
const MATRA = /[ऺ-ॏॢॣ]/; // dependent vowel signs, virama, nukta
// A story filed under another state's section is never a Maharashtra district story
// (UP and Bihar also have an Aurangabad, and Hindi local news is full of them).
const OTHER_STATES = new Set(["uttar", "bihar", "madhya", "rajasthan", "jharkhand", "haryana", "punjab",
  "chhattisgarh", "gujarat", "uttarakhand", "himachal", "odisha", "bengal", "assam", "karnataka", "telangana",
  "andhra", "kerala", "tamil"]);
const OTHER_STATES_HI = /बिहार|उत्तर प्रदेश|मध्य प्रदेश|राजस्थान|झारखंड|हरियाणा|छत्तीसगढ़/;

function lookup(tokens: string[], map: Map<string, string>): string | null {
  for (const t of tokens) {
    const id = map.get(t);
    if (id) return id;
  }
  return null;
}

/** True if `name` appears in `text` at the start of a word (so कारवाई doesn't match वाई). Very short names
 *  must also not run on into a vowel sign (so बीडीओ, "BDO", doesn't match बीड). */
function startsWord(text: string, name: string): boolean {
  let i = text.indexOf(name);
  while (i !== -1) {
    const atStart = i === 0 || !DEVANAGARI.test(text[i - 1]);
    const next = text[i + name.length] ?? "";
    if (atStart && !(name.length <= 3 && MATRA.test(next))) return true;
    i = text.indexOf(name, i + 1);
  }
  return false;
}

const split = (s: string) => s.split(/[-_.]+/).filter(Boolean);

/**
 * Which city/district a story belongs to:
 *   1. the paper's own section in the URL, most specific (deepest) first: /local/maharashtra/akola/buldhana/… → Buldhana
 *   2. a place name in the headline (English word or Devanagari)
 *   3. a place name in the URL slug
 * null = not a local story we can place.
 */
export function detectCity(url: string, title: string): string | null {
  let path = "";
  try {
    path = decodeURIComponent(new URL(url).pathname).toLowerCase();
  } catch {
    path = url.toLowerCase();
  }
  const lowerTitle = title.toLowerCase();
  const hint = `${path} ${lowerTitle}`;
  if (hint.includes("navi-mumbai") || hint.includes("navi mumbai") || title.includes("नवी मुंबई")) return "navi-mumbai";

  const segments = path.split("/").filter(Boolean);
  // a long hyphenated segment is an article slug, not a section, wherever it sits
  // (Economic Times: /wealth/invest/<slug>/articleshow/123.cms)
  const isSlug = (s: string, i: number) => i === segments.length - 1 || (s.match(/-/g) ?? []).length >= 3;
  const sections = segments.filter((s, i) => !isSlug(s, i)).flatMap(split).reverse(); // deepest first
  const slugs = segments.filter((s, i) => isSlug(s, i)).flatMap(split);
  let id = lookup(sections, SECTION_TOKEN)
    ?? lookup(lowerTitle.split(/[^a-z]+/), TOKEN)
    ?? (CITIES.find((city) => city.native.some((n) => startsWord(title, n)))?.id ?? null)
    ?? lookup(slugs, TOKEN);
  if (id && GROUP.get(id) === "mh" && (sections.some((t) => OTHER_STATES.has(t)) || OTHER_STATES_HI.test(title))) {
    id = null;
  }
  return id;
}
