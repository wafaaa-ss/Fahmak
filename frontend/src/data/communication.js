const defaultPreferences = {
  font: 1,
  pics: !0,
  audio: !1,
  autoAudio: !1,
  introNarration: !0,
  large: !1,
  high: !1,
  single: !1,
  auditoryScan: false,
  scanSpeed: 4,
  doubleWindow: 550,
  rate: 1,
  reduced: !1,
  mascot: !0,
  spacing: !1,
  complexity: !1,
  count: 6,
};

const makeNeed = (i, f, o, r, h, m = [], v = !1) => ({
  id: i,
  label: f,
  request: o,
  category: r,
  icon: h,
  keywords: m,
  urgent: v,
});

const needs = [
  makeNeed("water", "مَيّ", "بِدِّي مَيّ", "أساسي", "Droplets", [
    "مي",
    "ماء",
    "اشرب",
    "عطشان",
  ]),
  makeNeed("food", "أَكِل", "بِدِّي آكُل", "أساسي", "Utensils", [
    "اكل",
    "جوع",
    "طعام",
  ]),
  makeNeed("toilet", "الحَمّام", "بِدِّي أَرُوح عَ الحَمّام", "أساسي", "Bath", [
    "حمام",
    "مرحاض",
    "تواليت",
  ]),
  makeNeed("rest", "راحَة", "بِدِّي أَرْتاح", "أساسي", "BedDouble", [
    "ارتاح",
    "نوم",
    "راحه",
  ]),
  makeNeed("position", "غَيِّر وَضْعِيَّتِي", "بِدِّي أَغَيِّر وَضْعِيَّتِي", "أساسي", "Move", [
    "وضعي",
    "قعد",
    "قلب",
    "جلست",
  ]),
  makeNeed("nurse", "المُمَرِّض", "بِدِّي أَحْكِي مَع المُمَرِّض", "أساسي", "Stethoscope", [
    "ممرض",
    "تمريض",
  ]),
  makeNeed("pain", "وَجَع", "عِنْدِي وَجَع", "أعراض", "HeartPulse", [
    "وجع",
    "الم",
    "الم",
  ]),
  makeNeed("dizzy", "دَوْخَة", "عِنْدِي دَوْخَة", "أعراض", "RotateCw", [
    "دوخه",
    "دايخ",
    "دوار",
  ]),
  makeNeed("nausea", "غَثَيان", "عِنْدِي غَثَيان", "أعراض", "Waves", [
    "غثيان",
    "استفرغ",
    "زوع",
  ]),
  makeNeed(
    "breathe",
    "صُعُوبَة بِالتَّنَفُّس",
    "عِنْدِي صُعُوبَة بِالتَّنَفُّس",
    "أعراض",
    "Wind",
    ["تنفس", "نفس", "اختناق"],
    !0,
  ),
  makeNeed("cold", "بَرْدان", "أَنا بَرْدان", "أعراض", "Snowflake", ["برد", "بارد"]),
  makeNeed("hot", "حَرّان", "أَنا حَرّان", "أعراض", "ThermometerSun", [
    "حران",
    "حر",
    "سخن",
  ]),
  makeNeed("tired", "تَعْبان", "أَنا تَعْبان", "أعراض", "BatteryLow", [
    "تعب",
    "مرهق",
  ]),
  makeNeed("uncomfortable", "مِش مُرْتاح", "أَنا مِش مُرْتاح", "أعراض", "Frown", [
    "مش مرتاح",
    "مضايق",
  ]),
  makeNeed("fear", "خايِف", "أَنا خايِف", "تواصل", "ShieldAlert", ["خايف", "خوف"]),
  makeNeed("distress", "مُتْضايِق", "أَنا مُتْضايِق", "تواصل", "HeartCrack", [
    "متضايق",
    "زعلان",
  ]),
  makeNeed("family", "أَهْلِي", "بِدِّي أَشُوف أَهْلِي", "تواصل", "Users", [
    "اهل",
    "عيله",
    "عائل",
  ]),
  makeNeed(
    "clarify",
    "مِش فاهِم السُّؤالْ",
    "مِش فاهِم السُّؤال، مُمْكِن تْعِيدُه؟",
    "تواصل",
    "HelpCircle",
    ["مش فاهم", "ما فهم"],
  ),
  makeNeed(
    "help",
    "مُساعَدَة",
    "بِدِّي مُساعَدَة هَلَّق",
    "تواصل",
    "HandHelping",
    ["مساعده", "ساعد"],
    !0,
  ),
  makeNeed("blanket", "بَطّانِيَّة", "بِدِّي بَطّانِيَّة", "راحة", "BedDouble", [
    "بطاني",
    "حرام",
    "غطا",
    "غطاء",
    "لحاف",
  ]),
  makeNeed("pillow", "مَخَدَّة", "بِدِّي تْعَدِّل لِي المَخَدَّة", "راحة", "BedDouble", [
    "مخد",
    "وساد",
  ]),
  makeNeed("glasses", "نَظّارْتِي", "بِدِّي نَظّارْتِي", "راحة", "Glasses", ["نظار"]),
  makeNeed("phone", "تِلِفُونِي", "بِدِّي تِلِفُونِي", "راحة", "Smartphone", [
    "تلفون",
    "موبايل",
    "جوال",
    "هاتف",
  ]),
  makeNeed("hearing_aid", "سَمّاعَة الأُذُن", "بِدِّي سَمّاعَة الأُذُن", "راحة", "Ear", [
    "سماع",
    "اذن",
  ]),
  makeNeed("light_down", "خَفِّف الضَّوّ", "بِدِّي نْخَفِّف الضَّوّ", "راحة", "Lightbulb", [
    "ضو",
    "نور",
    "اضاء",
  ]),
  makeNeed("quiet", "هُدُوء", "بِدِّي هُدُوء شْوَيّ", "راحة", "VolumeX", [
    "هدوء",
    "ازعاج",
  ]),
  makeNeed("doctor", "الطَّبِيب", "بِدِّي أَحْكِي مَع الطَّبِيب", "تواصل", "Stethoscope", [
    "طبيب",
    "دكتور",
  ]),
];

const bodyLocations = [
  makeNeed("head", "راسِي", "عِنْدِي وَجَع بِراسِي", "مكان", "UserRound", [
    "راس",
    "صداع",
    "راس",
  ]),
  makeNeed("chest", "صَدْرِي", "عِنْدِي وَجَع بِصَدْرِي", "مكان", "HeartPulse", ["صدر"]),
  makeNeed("abdomen", "بَطْنِي", "عِنْدِي وَجَع بِبَطْنِي", "مكان", "CircleDot", [
    "بطن",
    "معده",
  ]),
  makeNeed("back", "ظَهْرِي", "عِنْدِي وَجَع بِظَهْرِي", "مكان", "UserRound", ["ظهر"]),
  makeNeed("arms", "إِيدِي", "عِنْدِي وَجَع بِإِيدِي", "مكان", "Hand", [
    "ايد",
    "ذراع",
    "يد",
  ]),
  makeNeed("legs", "رِجْلِي", "عِنْدِي وَجَع بِرِجْلِي", "مكان", "Footprints", [
    "رجل",
    "ساق",
    "قدم",
  ]),
  makeNeed(
    "other-location",
    "مَكان تانِي",
    "عِنْدِي وَجَع بِمَكان تانِي",
    "مكان",
    "MapPin",
    ["مكان تاني"],
  ),
];

const needCategories = [
  makeNeed("yes", "نَعَم", "نَعَم", "رد", "Check", []),
  makeNeed("no", "لَأ", "لَأ", "رد", "X", []),
  makeNeed("none", "وَلا واحِدْ", "وَلا واحِد مِن الخِيارات", "رد", "XCircle", []),
  makeNeed("other", "إِشِي تانِي", "بِدِّي إِشِي تانِي", "رد", "Plus", []),
];

const quickNeedIds = [
  {
    id: "no-pain",
    label: "مَا فِي وَجَع",
    value: 0,
    face: "Smile",
    color: "#258b70",
  },
  {
    id: "mild",
    label: "خَفِيف",
    value: 2,
    face: "Meh",
    color: "#73954c",
  },
  {
    id: "moderate",
    label: "مُتَوَسِّط",
    value: 5,
    face: "Frown",
    color: "#be852d",
  },
  {
    id: "severe",
    label: "شَدِيد",
    value: 8,
    face: "AlertCircle",
    color: "#c35c42",
  },
];

const demoCandidates = [...needs, ...bodyLocations, ...needCategories];

const needsById = Object.fromEntries(demoCandidates.map((i) => [i.id, i]));

const assessmentQuestions = [
  {
    key: "read",
    q: "بِتِقْدَر تِقْرَأ الكَلِمات بِسُهُولَة؟",
    hint: "مَثَلًا، كِلْمَة «مَيّ».",
    icon: "BookOpen",
  },
  {
    key: "images",
    q: "بِتِقْدَر تْمَيِّز الصُّوَر وَالرُّمُوز؟",
    hint: "مَثَلًا، صُورَة كاسَة مَيّ.",
    icon: "Image",
  },
  {
    key: "hear",
    q: "بِتِسْمَع الصَّوْت مْنِيح؟",
    hint: "جَرِّب زِرّ السَّمَّاعَة إِذَا بِدَّك.",
    icon: "Ear",
  },
  {
    key: "see",
    q: "بِتْشُوف العَناصِر عَلَى الشَّاشَة بِوُضُوح؟",
    hint: "إِذَا صِعِب عَلَيْك، بِنْكَبِّرْها.",
    icon: "Eye",
  },
  {
    key: "speak",
    q: "بِتِقْدَر تِحْكِي بِصَوْتَك؟",
    hint: "مِش ضَرُورِي تِحْكِي عَشان تِسْتَخْدِم فَاهْمَك.",
    icon: "MessageCircle",
  },
  {
    key: "touch",
    q: "بِتِقْدَر تِضْغَط عَلَى الشَّاشَة؟",
    hint: "بِإِصْبَعَك أَو بِأَيّ طَرِيقَة بِتْرِيحَك.",
    icon: "Hand",
  },
  {
    key: "move",
    q: "بِتْحَرِّك إِيدَك بِراحَة؟",
    hint: "بِنِقْدَر نِخَلِّي الْأَزْرَار أَكْبَر.",
    icon: "HandHelping",
  },
  {
    key: "multiple",
    q: "بِتِقْدَر تِخْتار مِن عِدَّة خِيارات؟",
    hint: "بِنِقْدَر نِعْرِض خِيَارَات أَقَلّ.",
    icon: "LayoutGrid",
  },
  {
    key: "switch",
    q: "بِتِقْدَر تِسْتَخْدِم زِرّ واحِد لِلاخْتِيار؟",
    hint: "الْخِيَارَات بِتْمُرّ وَحْدَة وَحْدَة.",
    icon: "CircleDot",
  },
];

function recommendPreferences(i = {}) {
  const f = i.touch === "no" || i.move === "no" || i.multiple === "no",
    o = i.see === "no" || i.see === "unsure",
    r = f && i.switch === "yes";
  return {
    ...defaultPreferences,
    pics: i.images !== "no",
    audio: !1,
    autoAudio: !1,
    introNarration: i.hear !== "no",
    large: f || o,
    font: o ? 1.3 : 1,
    high: !1,
    spacing: f,
    single: r,
    auditoryScan: i.see === "no" && i.hear !== "no",
    count: f ? 2 : 6,
    complexity: f,
  };
}

function describePreferences(i) {
  return i.single
    ? i.auditoryScan
      ? "مَسْح صَوْتِيّ · زِرّ واحِد"
      : "مَسْح بَصَرِيّ · زِرّ واحِد"
    : i.large
      ? "عَناصِر كَبِيرَة"
      : i.autoAudio
        ? "صَوْت وَصُوَر"
        : i.pics
          ? "صُوَر وَنَصّ"
          : "نَصّ وَصَوْت";
}

const exampleQuestions = [
  "كِيف حاسِس بِالجَوّ؟",
  "مُرْتاح بِالقَعْدَة؟",
  "شُو اللِّي مُضايِقَك هَسَّا؟",
  "بِدَّك مَيّ وَلا أَكِل؟",
  "وِين بِتْحِسّ بِالوَجَع؟",
  "بِدَّك نَظّارْتَك وَلا تِلِفُونَك؟",
  "بِدَّك بَطّانِيَّة؟",
  "بِدَّك أَعَدِّل المَخَدَّة وَلا أَغَيِّر وَضْعِيَّتَك؟",
];

const nowIso = () => new Date().toISOString();

const makeId = () => {
  var i, f;
  return (
    ((f = (i = globalThis.crypto) == null ? void 0 : i.randomUUID) == null
      ? void 0
      : f.call(i)) || Date.now() + "-" + Math.random().toString(16).slice(2)
  );
};

const formatDate = (i) =>
  i
    ? new Intl.DateTimeFormat("ar-PS", {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      }).format(new Date(i))
    : "";

const statusLabels = {
  draft: "مُسَوَّدَة",
  processing: "قَيْد التَّحْضِير",
  review: "بِانْتِظار المُراجَعَة",
  awaiting: "بِانْتِظار إِجابَة المَرِيض",
  selected: "تَمّ الاخْتِيار · غَيْر مُؤَكَّد",
  confirmed: "إِجابَة مُؤَكَّدَة",
  completed: "مُكْتَمِلَة",
  cancelled: "مُلْغاة",
  failed: "تَعَذَّر التَّحْضِير",
  pending: "بِانْتِظار الإِقْرار",
  ack: "تَمَّت مُراجَعَتُها",
  resolved: "تَمَّ إِغْلاقُها",
};

const normalizeArabic = (i) =>
  String(i)
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[\u064b-\u065f\u0670]/g, "")
    .replace(/[أإآ]/g, "ا")
    .replace(/ة/g, "ه")
    .replace(/ى/g, "ي");

export {
  defaultPreferences,
  needs,
  needsById,
  bodyLocations,
  assessmentQuestions,
  recommendPreferences,
  describePreferences,
  exampleQuestions,
  nowIso,
  makeId,
  formatDate,
  statusLabels,
  normalizeArabic,
  quickNeedIds,
  demoCandidates,
};
