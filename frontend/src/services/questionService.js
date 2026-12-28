import { requestJson } from "./communicationService.js";

const validId = (id) => typeof id === "string" && /^[a-f0-9]{32}$/.test(id);

export async function transcribe(wav, signal) {
  const body = new FormData();
  body.append("audio", wav, "question.wav");
  const draft = await requestJson("/transcribe", { method: "POST", body, signal }, 600000);
  if (!validId(draft?.draft_id) || typeof draft.raw_text !== "string" ||
      typeof draft.text !== "string" || draft.requires_confirmation !== true)
    throw new Error("لم يصل تفريغ صالح للمراجعة.");
  return draft;
}

export function generate(question, draft, signal) {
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
    question, source: "backend", authorized: true, both: false,
    multi: result.response_type === "multiple_choice",
    options: labels.map((label, i) => ({ id: "response-" + i, label, request: label })),
  };
}
