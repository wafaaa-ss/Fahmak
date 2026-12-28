import { backendHealth, requestJson } from "./communicationService.js";

const validId = (id) => typeof id === "string" && /^[a-f0-9]{32}$/.test(id);

export async function transcribe(wav, signal) {
  const body = new FormData();
  body.append("audio", wav, "question.wav");
  const draft = await requestJson("/transcribe", { method: "POST", body, signal }, 600000);
  if (!validId(draft?.draft_id) || typeof draft.raw_text !== "string" ||
      typeof draft.text !== "string" || draft.requires_confirmation !== true || draft.review_status !== "unreviewed")
    throw new Error("لم يصل تفريغ صالح للمراجعة.");
  return draft;
}

export async function reviewTranscript(draft, text, action, signal) {
  if (!validId(draft?.draft_id)) throw new Error("انتهت المسودة. أعد التسجيل.");
  const receipt = await requestJson("/transcripts/review", {
    method: "POST", signal, headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ draft_id: draft.draft_id, text, action }),
  }, 20000);
  const status = receipt?.review_status;
  const corrected = text !== draft.raw_text;
  const confirmed = action === "confirm" && receipt?.reviewed_text === text &&
    status === (corrected ? "confirmed_corrected" : "confirmed_unchanged");
  if (!validId(receipt?.draft_id) || receipt.draft_id === draft.draft_id ||
      !(confirmed || (status === "correction_required" && receipt.reviewed_text === null)))
    throw new Error("تعذّر مطابقة مراجعة النص. أعد التسجيل.");
  return { ...draft, draft_id: receipt.draft_id, review_status: status, reviewed_text: receipt.reviewed_text };
}

export function clarifiedDraft(draft, result) {
  if (!validId(result.draft_id) || (result.draft_id === draft.draft_id &&
      !["transcript_review_required", "confirm_or_correct_transcript"].includes(result.reason))) throw new Error("تعذّر تجديد المسودة. أعد التسجيل.");
  return { ...draft, draft_id: result.draft_id, reviewed_text: null, review_status: "unreviewed" };
}

export async function generate(question, draft, signal) {
  if (draft && (!validId(draft.draft_id) || draft.reviewed_text !== question ||
      !["confirmed_unchanged", "confirmed_corrected"].includes(draft.review_status)))
    throw new Error("راجع النص أولًا.");
  // Scripted fixtures use the same response schema as the live classifier.
  const health = await backendHealth(signal);
  if (health?.status !== "ok" || health.mode !== "classifier")
    throw new Error("خادم التصنيف الفعلي غير متاح. لم يُرسَل السؤال.");
  return requestJson("/responses/generate", {
    method: "POST", signal, headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, confirmed: true, draft_id: draft?.draft_id }),
  }, 180000);
}

export function checkReview(id, signal) {
  if (!validId(id)) throw new Error("معرّف المراجعة غير صالح.");
  return requestJson("/responses/" + id, { signal }, 20000);
}

// Presentation metadata only. Never derive a response or rewrite its text.
const illustrations = new Map([
  ["بدي أشرب مي", { pictureId: "water" }],
  ["ما بدي أشرب مي", { icon: "XCircle" }],
  ["نعم", { icon: "CheckCircle2" }],
  ["لا", { icon: "XCircle" }],
  ["لا أعرف", { icon: "HelpCircle" }],
  ["برد", { icon: "Snowflake", category: "أعراض" }],
  ["حر", { icon: "ThermometerSun", category: "أعراض" }],
  ["مناسب", { icon: "Smile" }],
  ["براسي", { icon: "UserRound", site: "head" }],
  ["ببطني", { icon: "CircleDot", site: "abdomen" }],
  ["بظهري", { icon: "UserRound", site: "back" }],
  ["بمكان تاني", { icon: "MapPin" }],
]);

export function authorizedSession(result, question, reviewed = false) {
  const labels = result?.options;
  if (result?.status !== "success" ||
      result.reason !== (reviewed ? "human_approved" : "demo_library") ||
      result.allow_response_options !== true ||
      !["single_choice","multiple_choice"].includes(result.response_type) ||
      !Array.isArray(labels) || labels.length < 2 ||
      labels.some(label => typeof label !== "string" || !label.trim()) ||
      new Set(labels.map(label => label.trim().replace(/\s+/g," "))).size !== labels.length)
    throw new Error("لم يمنح الخادم إذنًا بعرض خيارات صالحة.");
  const multi = result.response_type === "multiple_choice";
  const options = labels.map((label, i) => ({
    id: "response-" + i, label, request: label,
    ...(illustrations.get(label) ?? { position: i + 1 }),
  }));
  // The current library only supports concurrent choices for pain locations.
  const both = multi && result.reason === "demo_library" && options.length === 2 &&
    options.every(option => option.site) && options[0].site !== options[1].site;
  return {
    question, originalText: question, source: "backend", answerSource: result.reason,
    authorized: true, both, multi, options,
  };
}
