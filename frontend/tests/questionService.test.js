import { test } from "node:test";
import assert from "node:assert/strict";
import { authorizedSession, checkReview, clarifiedDraft, generate, reviewTranscript, transcribe } from "../src/services/questionService.js";

const question = "بدك تشرب مي؟";
const draft = { draft_id: "a".repeat(32), raw_text: question, text: question,
  requires_confirmation: true, review_status: "unreviewed" };
const library = { status: "success", reason: "demo_library", allow_response_options: true,
  response_type: "single_choice", options: ["بدي أشرب مي", "ما بدي أشرب مي"] };

function requests(t, ...responses) {
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url, options) => {
    calls.push([new URL(url, "https://demo.invalid").pathname, options]);
    assert.equal(options.credentials, "include");
    assert.ok(responses.length);
    const next = responses.shift();
    return next instanceof Response ? next : Response.json(next);
  });
  return calls;
}

test("voice confirmation rotates the draft and binds the exact reviewed text", async t => {
  const id = "b".repeat(32);
  const calls = requests(t, draft, { draft_id: id, reviewed_text: question,
    review_status: "confirmed_unchanged" }, { status: "ok", mode: "classifier" }, library);
  const voice = await transcribe(new Blob(["test"]));
  await assert.rejects(generate(question, voice));
  const confirmed = await reviewTranscript(voice, question, "confirm");
  await assert.rejects(generate(question + "!", confirmed));
  await generate(question, confirmed);
  assert.deepEqual(calls.map(([path]) => path), ["/api/v1/transcribe",
    "/api/v1/transcripts/review", "/health", "/api/v1/responses/generate"]);
  assert.deepEqual(JSON.parse(calls.at(-1)[1].body), { question, confirmed: true, draft_id: id });
  const next = clarifiedDraft(confirmed, { draft_id: "c".repeat(32) });
  await assert.rejects(generate(question, next));
  assert.throws(() => clarifiedDraft(confirmed, { draft_id: id }));
});

test("scripted server and classifier failure never supply local options", async t => {
  const calls = requests(t, { status: "ok", mode: "scripted" },
    { status: "ok", mode: "classifier" },
    Response.json({ reason: "classifier_unavailable" }, { status: 503 }));
  await assert.rejects(generate(question));
  assert.equal(calls.length, 1);
  await assert.rejects(generate(question), { status: 503 });
  assert.equal(calls.length, 3);
});

test("only explicit permissions and original labels reach the answer screen", () => {
  for (const override of [{ allow_response_options: false }, { status: "unsupported" },
    { status: "clarification_required" }, { reason: "unknown" }, { options: ["نعم", "نعم"] }])
    assert.throws(() => authorizedSession({ ...library, ...override }, question));
  const result = authorizedSession(library, question);
  assert.equal(result.multi, false);
  assert.deepEqual(result.options.map(o => o.request), library.options);
  const multi = authorizedSession({ ...library, response_type: "multiple_choice",
    options: ["براسي", "ببطني"] }, "وين بتحس بوجع؟");
  assert.equal(multi.multi, true);
});

test("pending and rejected reviews cannot authorize a response", async t => {
  const id = "d".repeat(32);
  const approved = { ...library, reason: "human_approved" };
  const calls = requests(t, { status: "review_required", reason: "pending_human_review", review_id: id },
    { status: "clarification_required", reason: "review_rejected" }, approved);
  for (let i = 0; i < 2; i++) {
    const result = await checkReview(id);
    assert.throws(() => authorizedSession(result, question, true));
  }
  assert.throws(() => authorizedSession(approved, question));
  assert.equal(authorizedSession(await checkReview(id), question, true).answerSource, "human_approved");
  assert.ok(calls.every(([path]) => path === "/api/v1/responses/" + id));
});

test("illustration lookup preserves wording, order and unfamiliar labels", () => {
  const labels = ["بدي أشرب مي", "ما بدي أشرب مي", "خيار غير مألوف"];
  const { options } = authorizedSession({ ...library, options: labels }, question);
  assert.deepEqual(options.map(o => o.label), labels);
  assert.equal(options[0].pictureId, "water");
  assert.equal(options[1].icon, "XCircle");
  assert.equal(options[2].position, 3);
  assert.equal(options[2].pictureId, undefined);
});

test("both is limited to distinct compatible pairs with multiple selection", () => {
  const sites = { ...library, response_type: "multiple_choice", options: ["براسي", "ببطني"] };
  const location = "وين بتحس بوجع؟";
  assert.equal(authorizedSession(sites, location).both, true);
  assert.equal(authorizedSession({ ...sites, response_type: "single_choice" }, location).both, false);
  assert.equal(authorizedSession({ ...library, response_type: "multiple_choice" }, question).both, false);
  assert.equal(authorizedSession({ ...sites, options: [...sites.options, "بظهري"] }, location).both, false);
  assert.equal(authorizedSession({ ...sites, options: ["براسي", "بمكان تاني"] }, location).both, false);
});

test("polite and dialect variants keep their full labels and conservative images", () => {
  const labels = ["بِدّي مَيّ", "بدي أكل", "أنا تعبان", "بدي أروح عالحمام", "ما بدي أكل", "مي ولا أكل"];
  const { options } = authorizedSession({ ...library, options: labels }, question);
  assert.deepEqual(options.map(item => item.request), labels);
  assert.equal(options[0].pictureId, "water");
  assert.equal(options[1].pictureId, "food");
  assert.equal(options[2].icon, "BatteryLow");
  assert.equal(options[3].pictureId, "toilet");
  assert.equal(options[4].position, 5);
  assert.equal(options[5].position, 6);
});
