import {
  normalizeArabic,
  demoCandidates,
  bodyLocations,
  needsById,
  needs,
} from "../data/communication.js";
const compatibleIntents = new Set([
  "water",
  "food",
  "toilet",
  "rest",
  "position",
  "nurse",
  "blanket",
  "pillow",
  "glasses",
  "phone",
  "hearing_aid",
  "light_down",
  "quiet",
  "family",
  "doctor",
  "help",
  "pain",
  "dizzy",
  "nausea",
  "tired",
  "fear",
  "distress",
]);
function allowsBoth(options, allowMultiple, question, explicitlyAllowed = !1) {
  const ordinaryOptions = options.filter(
    (v) => !["none", "clarify"].includes(v.id),
  );
  if (
    ordinaryOptions.length !== 2 ||
    ordinaryOptions.some(
      (v) =>
        ["yes", "no", "none", "other", "clarify", "both"].includes(
          v.intentId || v.id,
        ) || String(v.id).startsWith("not-"),
    )
  )
    return !1;
  const intents = ordinaryOptions.map((v) => v.intentId || v.id);
  return intents.includes("cold") && intents.includes("hot")
    ? !1
    : explicitlyAllowed ||
        allowMultiple === !0 ||
        (/\s(ولا|او|ام)\s/.test(normalizeArabic(question)) &&
          intents.every((v) => compatibleIntents.has(v)));
}
const makeDemoOption = (i, f, o, r = "MessageCircle") => ({
  id: i,
  label: f,
  request: o,
  icon: r,
});
const generateDemoOptions = (i) => {
  const f = normalizeArabic(i);
  if (
    /جرعه|دواء|ادويه|علاج|تشخيص|عملية|عمليه|توقيع|موافقه|حقنه|ابره|مسكن|مضاد/.test(
      f,
    )
  )
    throw new Error("clinical-question");
  const o = (S) =>
      demoCandidates.filter((E) => {
        var y;
        return (
          ((y = E.keywords) == null
            ? void 0
            : y.some((N) => S.includes(normalizeArabic(N)))) &&
          !["clarify", "none", "other", "yes", "no"].includes(E.id)
        );
      }),
    r = makeDemoOption("comfortable", "مُرْتاح", "أَنا مُرْتاح", "Smile"),
    h = makeDemoOption(
      "temperature-ok",
      "الجَوّ مُناسِب",
      "الجَوّ مُناسِب إِلِي",
      "Smile",
    );
  let m,
    v = !1;
  const p = o(f);
  if (/\s(ولا|او|ام)\s/.test(f) && p.length >= 2) m = p;
  else if (/وين|اين|مكان/.test(f) && /وجع|الم/.test(f)) m = bodyLocations;
  else if (/الجو|الحراره|بردان|حران|حاسس.*برد|حاسس.*حر/.test(f))
    m = [needsById.cold, needsById.hot, h];
  else if (/مرتاح|قعده|القعده|وضعيت|المخده/.test(f) && !/وجع|الم/.test(f))
    m = [r, needsById.uncomfortable, needsById.position, needsById.pillow];
  else if (/شو|ماذا|ايش/.test(f) && /مضايق|ضايق|حاس|وجع|تعب|اعراض/.test(f))
    ((m = needs.filter((S) => S.category === "أعراض")), (v = !0));
  else if (/شو|ماذا|ايش/.test(f) && /بدك|تحتاج|حاب|طلب/.test(f))
    ((m = needs.filter((S) => S.category === "أساسي")), (v = !0));
  else if (/قديش|كم|شده/.test(f) && /وجع|الم/.test(f))
    m = [
      makeDemoOption("pain-none", "مَا فِي وَجَع", "مَا فِي وَجَع", "Smile"),
      makeDemoOption("pain-low", "وَجَع خَفِيف", "عِنْدِي وَجَع خَفِيف", "Meh"),
      makeDemoOption("pain-middle", "وَجَع مُتَوَسِّط", "عِنْدِي وَجَع مُتَوَسِّط", "Frown"),
      makeDemoOption("pain-high", "وَجَع شَدِيد", "عِنْدِي وَجَع شَدِيد", "AlertCircle"),
    ];
  else if (p.length > 1) ((m = p), (v = !0));
  else if (p.length === 1 && /بدك|هل|حاب|بتحتاج|عندك|حاسس/.test(f)) {
    const S = p[0];
    m = [
      S,
      makeDemoOption(
        "not-" + S.id,
        "مِش " + (S.category === "أعراض" ? "حاسِس فِيها" : "بِحاجَة إِلَها"),
        S.category === "أعراض" ? "مَا عِنْدِي " + S.label : "مِش بِحاجَة لِ" + S.label,
        "X",
      ),
    ];
  } else if (p.length === 1) m = p;
  else throw new Error("unsupported-question");
  const x = allowsBoth(m, v, i);
  return {
    options: m.map((S) => ({
      ...S,
    })),
    multi: v || x,
    both: x,
    source: "demo",
    question: i,
  };
};
export { generateDemoOptions, allowsBoth };
