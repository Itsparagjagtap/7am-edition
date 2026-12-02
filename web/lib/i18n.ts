import type { ContentType, Lang, Level, Section, Subject } from "./types";

export type Tri = Record<Lang, string>;

export const UI = {
  brandTag: { en: "The 7 AM news digest", hi: "सुबह 7 बजे का समाचार सार", mr: "सकाळी ७ चा बातमी सारांश" },
  today: { en: "Today's 7AM Edition", hi: "आज का सुबह 7 बजे का संस्करण", mr: "आजची सकाळी ७ ची आवृत्ती" },
  navToday: { en: "Today", hi: "आज", mr: "आज" },
  navExam: { en: "Exam", hi: "परीक्षा", mr: "परीक्षा" },
  navPapers: { en: "All papers", hi: "सभी अख़बार", mr: "सर्व वृत्तपत्रे" },
  navCity: { en: "My City", hi: "मेरा शहर", mr: "माझे शहर" },
  cityTitle: { en: "All news, or just your city", hi: "सभी ख़बरें, या सिर्फ़ आपका शहर", mr: "सर्व बातम्या, किंवा फक्त तुमचे शहर" },
  cityIntro: {
    en: "All news from every paper, newest first. Pick one or more cities or districts for local news; tap again to remove.",
    hi: "हर अख़बार की सभी ख़बरें, नई पहले। स्थानीय ख़बरों के लिए एक या ज़्यादा शहर/ज़िले चुनें; हटाने के लिए फिर दबाएँ।",
    mr: "प्रत्येक वृत्तपत्रातील सर्व बातम्या, नवीन आधी. स्थानिक बातम्यांसाठी एक किंवा अधिक शहरे/जिल्हे निवडा; काढण्यासाठी पुन्हा दाबा.",
  },
  cityGroupMh: { en: "Maharashtra — cities & districts", hi: "महाराष्ट्र — शहर और ज़िले", mr: "महाराष्ट्र — शहरे व जिल्हे" },
  cityGroupIn: { en: "Other cities in India", hi: "भारत के अन्य शहर", mr: "भारतातील इतर शहरे" },
  allNews: { en: "All news", hi: "सभी ख़बरें", mr: "सर्व बातम्या" },
  showAllNews: { en: "Show all news", hi: "सभी ख़बरें दिखाएँ", mr: "सर्व बातम्या दाखवा" },
  cityNone: { en: "No local stories for this city today.", hi: "आज इस शहर की कोई स्थानीय ख़बर नहीं।", mr: "आज या शहराची स्थानिक बातमी नाही." },
  papersTitle: { en: "Every paper, every story", hi: "हर अख़बार, हर ख़बर", mr: "प्रत्येक वृत्तपत्र, प्रत्येक बातमी" },
  all: { en: "All", hi: "सभी", mr: "सर्व" },
  allTypes: { en: "All types", hi: "सभी प्रकार", mr: "सर्व प्रकार" },
  examChip: { en: "Exam", hi: "परीक्षा", mr: "परीक्षा" },
  search: {
    en: "Search any news or newspaper…",
    hi: "कोई भी ख़बर या अख़बार खोजें…",
    mr: "कोणतीही बातमी किंवा वृत्तपत्र शोधा…",
  },
  papersHeading: { en: "Newspapers", hi: "अख़बार", mr: "वृत्तपत्रे" },
  inEdition: { en: "In today's edition", hi: "आज के संस्करण में", mr: "आजच्या आवृत्तीत" },
  allArticles: { en: "All articles from the day's papers", hi: "सभी अख़बारों की ख़बरें", mr: "सर्व वृत्तपत्रांतील बातम्या" },
  searchingAll: { en: "Searching all of the day's papers…", hi: "सभी अख़बारों में खोज रहे हैं…", mr: "सर्व वृत्तपत्रांत शोधत आहोत…" },
  moreArticles: { en: "Show more articles", hi: "और ख़बरें दिखाएँ", mr: "आणखी बातम्या दाखवा" },
  clear: { en: "Clear", hi: "हटाएँ", mr: "काढा" },
  noPaperToday: { en: "No stories today", hi: "आज कोई ख़बर नहीं", mr: "आज बातमी नाही" },
  stories: { en: "stories", hi: "ख़बरें", mr: "बातम्या" },
  examStories: { en: "for exam prep", hi: "परीक्षा के लिए", mr: "परीक्षेसाठी" },
  papers: { en: "papers", hi: "अख़बार", mr: "वृत्तपत्रे" },
  loadMore: { en: "Show more stories", hi: "और ख़बरें दिखाएँ", mr: "आणखी बातम्या दाखवा" },
  noMatch: { en: "No stories match these filters.", hi: "इन फ़िल्टरों से कोई ख़बर नहीं मिली।", mr: "या फिल्टरनुसार एकही बातमी नाही." },
  reset: { en: "Clear filters", hi: "फ़िल्टर हटाएँ", mr: "फिल्टर काढा" },
  noEdition: { en: "No edition published yet.", hi: "अभी कोई संस्करण प्रकाशित नहीं हुआ।", mr: "अद्याप एकही आवृत्ती प्रकाशित झालेली नाही." },
  noEditionHint: {
    en: "Run the data script once: python 7am_edition.py",
    hi: "डेटा स्क्रिप्ट एक बार चलाएँ: python 7am_edition.py",
    mr: "डेटा स्क्रिप्ट एकदा चालवा: python 7am_edition.py",
  },
  examTitle: { en: "Daily current affairs for UPSC & MPSC", hi: "UPSC और MPSC के लिए दैनिक करेंट अफेयर्स", mr: "UPSC व MPSC साठी दैनंदिन चालू घडामोडी" },
  examIntro: {
    en: "Only stories with real syllabus value, grouped by subject.",
    hi: "सिर्फ़ पाठ्यक्रम के लिए उपयोगी ख़बरें, विषय के अनुसार।",
    mr: "फक्त अभ्यासक्रमासाठी उपयुक्त बातम्या, विषयानुसार.",
  },
  noExam: { en: "No exam-relevant stories in this edition.", hi: "इस संस्करण में परीक्षा से जुड़ी कोई ख़बर नहीं।", mr: "या आवृत्तीत परीक्षेशी संबंधित बातमी नाही." },
  loadFailed: { en: "Could not load this edition.", hi: "यह संस्करण लोड नहीं हो सका।", mr: "ही आवृत्ती लोड झाली नाही." },
  readOriginal: { en: "Read on", hi: "पढ़ें", mr: "वाचा" },
  close: { en: "Close", hi: "बंद करें", mr: "बंद करा" },
  footer: {
    en: "Summaries are made automatically from each newspaper's own reporting. Read the full story on the original newspaper's website. All rights belong to the respective publishers.",
    hi: "सारांश हर अख़बार की अपनी रिपोर्ट से अपने-आप बनाए जाते हैं। पूरी ख़बर मूल अख़बार की वेबसाइट पर पढ़ें। सभी अधिकार संबंधित प्रकाशकों के पास हैं।",
    mr: "सारांश प्रत्येक वृत्तपत्राच्या स्वतःच्या वार्तांकनातून आपोआप तयार केले जातात. संपूर्ण बातमी मूळ वृत्तपत्राच्या संकेतस्थळावर वाचा. सर्व हक्क संबंधित प्रकाशकांकडे आहेत.",
  },
  free: { en: "Free forever. No login, no ads.", hi: "हमेशा मुफ़्त। न लॉगिन, न विज्ञापन।", mr: "कायम मोफत. लॉगिन नाही, जाहिराती नाहीत." },
  skip: { en: "Skip to stories", hi: "ख़बरों पर जाएँ", mr: "बातम्यांकडे जा" },
  why: { en: "Why it matters", hi: "क्यों अहम", mr: "का महत्त्वाचे" },
} satisfies Record<string, Tri>;

export function coveredBy(n: number): Tri {
  if (n <= 1) return { en: "1 paper", hi: "1 अख़बार", mr: "१ वृत्तपत्र" };
  return { en: `Covered by ${n} papers`, hi: `${n} अख़बारों में`, mr: `${toMr(n)} वृत्तपत्रांत` };
}

export function liveNow(n: number): Tri {
  return { en: `${n} reading now`, hi: `${n} अभी पढ़ रहे हैं`, mr: `${toMr(n)} आत्ता वाचत आहेत` };
}

export function num(n: number): Tri {
  return { en: String(n), hi: String(n), mr: toMr(n) };
}

export function articlesToday(n: number): Tri {
  return { en: `${n} today`, hi: `आज ${n}`, mr: `आज ${toMr(n)}` };
}

export function fromPaper(name: string, native: string | null, n: number): Tri {
  const local = native || name;
  return {
    en: `Everything from ${name} · ${n} ${n === 1 ? "article" : "articles"}`,
    hi: `${local} की सभी ख़बरें · ${n}`,
    mr: `${local} मधील सर्व बातम्या · ${toMr(n)}`,
  };
}

export function noResults(q: string, papers: number): Tri {
  return {
    en: `Nothing found for “${q}”. Search covers every story collected from ${papers} newspapers — try a person, place, topic or paper name.`,
    hi: `“${q}” के लिए कुछ नहीं मिला। खोज ${papers} अख़बारों की सभी ख़बरों में होती है — किसी व्यक्ति, जगह, विषय या अख़बार का नाम आज़माएँ।`,
    mr: `“${q}” साठी काहीही सापडले नाही. शोध ${toMr(papers)} वृत्तपत्रांतील सर्व बातम्यांत होतो — व्यक्ती, ठिकाण, विषय किंवा वृत्तपत्राचे नाव वापरून पाहा.`,
  };
}

export const PAPER_NOTE: Record<string, Tri> = {
  "site blocks automated readers": { en: "site blocks automated readers", hi: "साइट स्वचालित रीडर को रोकती है", mr: "साइट स्वयंचलित वाचकांना रोखते" },
  "site does not allow automated readers": { en: "site does not allow automated readers", hi: "साइट स्वचालित रीडर की अनुमति नहीं देती", mr: "साइट स्वयंचलित वाचकांना परवानगी देत नाही" },
  "site's security certificate is broken": { en: "site's security certificate is broken", hi: "साइट का सुरक्षा प्रमाणपत्र ख़राब है", mr: "साइटचे सुरक्षा प्रमाणपत्र बिघडले आहे" },
  "site moved or closed": { en: "site moved or closed", hi: "साइट बदली या बंद हुई", mr: "साइट बदलली किंवा बंद झाली" },
  "site not responding": { en: "site not responding", hi: "साइट जवाब नहीं दे रही", mr: "साइट प्रतिसाद देत नाही" },
  "no new stories in the last 24 hours": { en: "no new stories in the last 24 hours", hi: "पिछले 24 घंटे में कोई नई ख़बर नहीं", mr: "गेल्या २४ तासांत नवी बातमी नाही" },
  "no readable feed found": { en: "no readable feed found", hi: "पढ़ने योग्य फ़ीड नहीं मिली", mr: "वाचण्याजोगे फीड सापडले नाही" },
};

export function toMr(n: number): string {
  return String(n).replace(/\d/g, (d) => "०१२३४५६७८९"[Number(d)]);
}

export const LANG_LABEL: Record<Lang, { short: string; name: Tri }> = {
  en: { short: "EN", name: { en: "English", hi: "अंग्रेज़ी", mr: "इंग्रजी" } },
  hi: { short: "हिं", name: { en: "Hindi", hi: "हिंदी", mr: "हिंदी" } },
  mr: { short: "मरा", name: { en: "Marathi", hi: "मराठी", mr: "मराठी" } },
};

export const TOGGLE_LABEL: Record<Lang, string> = { en: "English", hi: "हिंदी", mr: "मराठी" };

export function fallbackNote(actual: Lang): Tri {
  const n = LANG_LABEL[actual].name;
  return {
    en: `Shown in ${n.en} — no English version yet`,
    hi: `${n.hi} में — हिंदी संस्करण उपलब्ध नहीं`,
    mr: `${n.mr} मध्ये — मराठी आवृत्ती उपलब्ध नाही`,
  };
}

export const SECTION_LABEL: Record<Section, Tri> = {
  Politics: { en: "Politics", hi: "राजनीति", mr: "राजकारण" },
  Economy: { en: "Economy", hi: "अर्थव्यवस्था", mr: "अर्थव्यवस्था" },
  Business: { en: "Business", hi: "व्यापार", mr: "व्यवसाय" },
  World: { en: "World", hi: "दुनिया", mr: "जग" },
  Sports: { en: "Sports", hi: "खेल", mr: "क्रीडा" },
  "Science & Tech": { en: "Science & Tech", hi: "विज्ञान-तकनीक", mr: "विज्ञान-तंत्रज्ञान" },
  Environment: { en: "Environment", hi: "पर्यावरण", mr: "पर्यावरण" },
  Health: { en: "Health", hi: "स्वास्थ्य", mr: "आरोग्य" },
  Education: { en: "Education", hi: "शिक्षा", mr: "शिक्षण" },
  Entertainment: { en: "Entertainment", hi: "मनोरंजन", mr: "मनोरंजन" },
  Maharashtra: { en: "Maharashtra", hi: "महाराष्ट्र", mr: "महाराष्ट्र" },
  "City/Local": { en: "City", hi: "शहर", mr: "शहर" },
  Other: { en: "Other", hi: "अन्य", mr: "इतर" },
};

export const SECTION_ORDER: Section[] = [
  "Politics", "Economy", "World", "Maharashtra", "Science & Tech", "Environment", "Business", "Sports",
  "Health", "Education", "Entertainment", "City/Local", "Other",
];

export const TYPE_LABEL: Record<ContentType, Tri> = {
  News: { en: "News", hi: "ख़बर", mr: "बातमी" },
  Opinion: { en: "Opinion", hi: "राय", mr: "मत" },
  Editorial: { en: "Editorial", hi: "संपादकीय", mr: "अग्रलेख" },
  Explainer: { en: "Explainer", hi: "समझिए", mr: "समजून घ्या" },
  Interview: { en: "Interview", hi: "इंटरव्यू", mr: "मुलाखत" },
  Analysis: { en: "Analysis", hi: "विश्लेषण", mr: "विश्लेषण" },
};

export const TYPE_ORDER: ContentType[] = ["News", "Opinion", "Editorial", "Explainer", "Interview", "Analysis"];

/** Pill colours: News blue · Opinion orange · Editorial purple · Explainer green · Interview teal · Analysis slate */
export const TYPE_STYLE: Record<ContentType, string> = {
  News: "bg-blue-50 text-blue-800 ring-blue-200 dark:bg-blue-950/60 dark:text-blue-200 dark:ring-blue-800/70",
  Opinion: "bg-orange-50 text-orange-800 ring-orange-200 dark:bg-orange-950/60 dark:text-orange-200 dark:ring-orange-800/70",
  Editorial: "bg-purple-50 text-purple-800 ring-purple-200 dark:bg-purple-950/60 dark:text-purple-200 dark:ring-purple-800/70",
  Explainer: "bg-green-50 text-green-800 ring-green-200 dark:bg-green-950/60 dark:text-green-200 dark:ring-green-800/70",
  Interview: "bg-teal-50 text-teal-800 ring-teal-200 dark:bg-teal-950/60 dark:text-teal-200 dark:ring-teal-800/70",
  Analysis: "bg-slate-100 text-slate-700 ring-slate-300 dark:bg-slate-800/70 dark:text-slate-200 dark:ring-slate-600",
};

export const SUBJECT_LABEL: Record<Subject, Tri> = {
  Polity: { en: "Polity", hi: "राजव्यवस्था", mr: "राज्यव्यवस्था" },
  Economy: { en: "Economy", hi: "अर्थव्यवस्था", mr: "अर्थव्यवस्था" },
  Environment: { en: "Environment", hi: "पर्यावरण", mr: "पर्यावरण" },
  Geography: { en: "Geography", hi: "भूगोल", mr: "भूगोल" },
  "History & Culture": { en: "History & Culture", hi: "इतिहास व संस्कृति", mr: "इतिहास व संस्कृती" },
  "Science & Tech": { en: "Science & Tech", hi: "विज्ञान-तकनीक", mr: "विज्ञान-तंत्रज्ञान" },
  "International Relations": { en: "International Relations", hi: "अंतरराष्ट्रीय संबंध", mr: "आंतरराष्ट्रीय संबंध" },
  Security: { en: "Security", hi: "सुरक्षा", mr: "सुरक्षा" },
  "Social Issues": { en: "Social Issues", hi: "सामाजिक मुद्दे", mr: "सामाजिक प्रश्न" },
  "Government Schemes": { en: "Govt Schemes", hi: "सरकारी योजनाएँ", mr: "सरकारी योजना" },
  "Maharashtra GK": { en: "Maharashtra GK", hi: "महाराष्ट्र सामान्य ज्ञान", mr: "महाराष्ट्र सामान्य ज्ञान" },
};

export const SUBJECT_ORDER: Subject[] = [
  "Polity", "Economy", "International Relations", "Environment", "Science & Tech", "Government Schemes",
  "Social Issues", "Security", "Geography", "History & Culture", "Maharashtra GK",
];

export const LEVEL_LABEL: Record<Level, Tri> = {
  Prelims: { en: "Prelims", hi: "प्रारंभिक", mr: "पूर्व" },
  Mains: { en: "Mains", hi: "मुख्य", mr: "मुख्य" },
  Both: { en: "Prelims + Mains", hi: "प्रारंभिक + मुख्य", mr: "पूर्व + मुख्य" },
};

export const LOCALE: Record<Lang, string> = { en: "en-IN", hi: "hi-IN", mr: "mr-IN" };
