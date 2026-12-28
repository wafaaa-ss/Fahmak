import { requestJson } from "./communicationService.js";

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

export function generate(question, draft, signal) {
  if (draft && (!validId(draft.draft_id) || draft.reviewed_text !== question ||
      !["confirmed_unchanged", "confirmed_corrected"].includes(draft.review_status)))
    throw new Error("راجع النص أولًا.");
  return requestJson("/responses/generate", {
    method: "POST", signal, headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, confirmed: true, draft_id: draft?.draft_id }),
  }, 180000);
}

export function checkReview(id, signal) {
  if (!validId(id)) throw new Error("معرّف المراجعة غير صالح.");
  return requestJson("/responses/" + id, { signal }, 20000);
}

export function authorizedSession(result, question) {
  const labels = result?.options;
  if (result?.status !== "success" || result.allow_response_options !== true ||
      !["single_choice","multiple_choice"].includes(result.response_type) ||
      !Array.isArray(labels) || labels.length < 2 ||
      labels.some(label => typeof label !== "string" || !label.trim()) ||
      new Set(labels.map(label => label.trim().replace(/\s+/g," "))).size !== labels.length)
    throw new Error("لم يمنح الخادم إذنًا بعرض خيارات صالحة.");
  return {
    question, originalText: question, source: "backend", authorized: true, both: false,
    multi: result.response_type === "multiple_choice",
    options: labels.map((label, i) => ({ id: "response-" + i, label, request: label, position: i + 1 })),
  };
}
