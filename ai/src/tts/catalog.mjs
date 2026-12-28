// Speaker text driven by app data, plus the fixed sentences used in the views.
import {
  assessmentQuestions, bodyLocations, demoCandidates, exampleQuestions, quickNeedIds,
} from "../../../frontend/src/data/communication.js";
import { introduction } from "../../../frontend/src/data/welcome.js";
import { generateDemoOptions } from "../../../frontend/src/services/demoQuestions.js";

import { guidance, answers } from "../../../frontend/src/data/guidance.js";

const prompts = [
  ...Object.values(guidance).map(({ text, sub }) => [text, sub]),
  ...[answers.clarify, answers.confirm, answers.choose].flatMap((text) => [
    [text, answers.multiple], [text, answers.single],
  ]),
];

const examples = [
  ...exampleQuestions,
  "قَدِّيش الوَجَع؟",
  "بِدَّك مَيّ؟",
].map((question) => generateDemoOptions(question));
const optionText = ({ request, label }) => request || label;
const canonical = (text) => text.normalize("NFC").trim().replace(/\s+/gu, " ");

const phrases = [
  ...introduction.map(({ text }) => text),
  ...assessmentQuestions.flatMap(({ q, hint }) => [q, `${q} ${hint}`]),
  ...prompts.map((pair) => pair.join(" ")),
  ...demoCandidates.flatMap(({ label, request }) => [label, request]),
  ...quickNeedIds.map(({ label }) => label),
  ...examples.flatMap(({ question, options, both }) => [
    question, ...options.flatMap(({ label, request }) => [label, request]),
    ...(both ? [options.map(optionText).join("، و")] : []),
  ]),
  ...bodyLocations.flatMap(({ request }) => Array.from({ length: 10 }, (_, i) => {
    const score = i + 1;
    const { label } = quickNeedIds[score < 4 ? 1 : score < 7 ? 2 : 3];
    return `${request}، الْوَجَع ${label}، ${score} مِن 10`;
  })),
  "شُو بِدَّك؟", "خُذْ وَقْتَك.", "أَنا مَعَك.", "بِدِّي أَشْرَب مَيّ.",
  "لَأ، بِدِّي أَغَيِّر الجَواب", "مَا عِنْدِي وَجَع.",
  "نَعَم، بَقْدَر", "لَأ، بِصْعَب عَلَيّ", "مِش مُتْأَكِّد",
  "مُتابَعَة", "تَخَطِّي السُّؤَال", "رُجُوع", "راجِع رِسالْتِي", "راجِع جَوابِي",
  "الرَّئِيسِيَّة", "بِدِّي أَطْلُب إِشِي", "سُؤال لِلْمَرِيض",
  "فِي إِشِي بِيوْجَعْنِي", "بِدِّي المُمَرِّض",
  "بِدِّي مَيّ", "لِسَّا مَا اخْتَرْت", "الثِّنَيْن مَع بَعْضْ",
  "نَعَم، هاد قَصْدِي", "نَعَم، هَاد قَصْدِي", "بِدِّي أَغَيِّر الْجَوَاب",
  "سُؤال آخَرْ", "إِلْغاء", "هَيْك قَصْدَك؟", "تَمام! رِسالْتَك جاهِزَة.", "تَمَّ تَأْكِيد الرِّسالَة",
  "مَا رَح نِأَكِّد إِشِي إِلّا لَمّا تِخْتار.", "رِسالْتَك واضِحَة وَجاهِزَة لِلشَّخْص اللِّي مَعَك.",
];

process.stdout.write(JSON.stringify([...new Set(phrases.filter(Boolean).map(canonical))].sort()));
