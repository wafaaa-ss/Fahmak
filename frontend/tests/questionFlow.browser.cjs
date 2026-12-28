// Run against the local Vite server with playwright-core on NODE_PATH.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { chromium } = require("playwright-core");

const question = "بدك تشرب مي؟";
const unavailable = "ما فِي خِيارات مُتاحَة حَالِيًّا";
const ask = process.env.FAHMAK_TEST_ASK || "http://127.0.0.1:5173/#/patient/ask";
const receipt = "b".repeat(32);
const success = { status: "success", reason: "demo_library", allow_response_options: true,
  response_type: "single_choice", options: ["بدي أشرب مي", "ما بدي أشرب مي"] };
const pending = { status: "review_required", reason: "pending_human_review", review_id: "d".repeat(32) };

test("question outcomes in the recording dialog", async t => {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  t.after(() => browser.close());
  const { encodeWav } = await import("../src/services/audio.js");
  const wav = Buffer.from(await encodeWav(new Float32Array(1600).fill(0.1)).arrayBuffer());

  async function open(t, reply, { status = 200, ambiguous = false, single = false } = {}) {
    const page = await browser.newPage();
    t.after(() => page.close());
    page.setDefaultTimeout(5000);
    const generated = [];
    const input = reply?.response_type === "multiple_choice" ? "وين بتحس بوجع؟" : question;
    if (single) await page.addInitScript(() => localStorage.setItem("fahmak-access-v11",
      JSON.stringify({ single: true, auditoryScan: true, scanSpeed: 10 })));
    await page.route(/\/(?:api\/v1\/.*|health)$/, route => {
      const path = new URL(route.request().url()).pathname;
      if (path === "/health") return route.fulfill({ json: { status: "ok", mode: "classifier" } });
      if (path.endsWith("/transcribe")) return route.fulfill({ json: {
        draft_id: "a".repeat(32), text: input, raw_text: input,
        decision: ambiguous ? "CLARIFY" : "NO_KNOWN_CORRECTION",
        requires_confirmation: true, review_status: "unreviewed",
      } });
      if (path.endsWith("/transcripts/review")) return route.fulfill({ json: {
        draft_id: receipt, reviewed_text: input, review_status: "confirmed_unchanged",
      } });
      if (path.endsWith("/responses/generate")) {
        generated.push(route.request().postDataJSON());
        return route.fulfill({ status, json: reply });
      }
      if (path.endsWith(pending.review_id))
        return route.fulfill({ json: { ...success, reason: "human_approved" } });
      return route.abort();
    });
    await page.goto(ask);
    await page.locator(".record-primary").click();
    await page.locator(".modal input[type=file]").setInputFiles({ name: "test.wav", mimeType: "audio/wav", buffer: wav });
    const confirm = page.getByText("تأكيد وإرسال السؤال");
    if (ambiguous) {
      assert.ok(await confirm.isDisabled());
      assert.deepEqual(generated, []);
    } else {
      await Promise.all([
        page.waitForResponse(r => r.url().endsWith("/responses/generate")),
        confirm.click(),
      ]);
      assert.deepEqual(generated, [{ question: input, confirmed: true, draft_id: receipt }]);
    }
    return page;
  }

  for (const [status, reason, http] of [
    ["review_required", "generation_disabled"], ["review_required", "budget_exhausted"],
    ["unsupported", "outside_scope"], ["clarification_required", "verifier_disagreement"],
    ["clarification_required", "no_options"], ["technical_error", "generator_unavailable", 503],
    ["success", "demo_library"],
  ]) await t.test(reason, async t => {
    const page = await open(t, { ...success, status, reason, allow_response_options: false }, { status: http });
    await page.getByText(unavailable).waitFor();
    assert.equal(await page.locator(".center-state .sub").innerText(), question);
    assert.equal(await page.locator("textarea, .answer-grid").count(), 0);
    if (reason === "generation_disabled") {
      await page.getByRole("button", { name: "سُؤال آخَرْ" }).click();
      assert.equal(await page.locator("textarea").inputValue(), "");
    } else {
      await page.locator(".center-state button").first().click();
      await page.waitForURL("**/#/patient/home");
    }
  });
  await t.test("uncertain recording", t => open(t, null, { ambiguous: true }));
  await t.test("eligibility abstention cannot reopen a confirmed voice draft", async t => {
    const page = await open(t, {
      status: "clarification_required", reason: "verifier_ambiguous", failure_stage: "eligibility",
      allow_response_options: false, options: [], original_question: question, draft_id: "c".repeat(32),
    });
    await page.getByText(unavailable).waitFor();
    assert.equal(await page.locator(".center-state .sub").innerText(), question);
    assert.equal(await page.locator(".modal, textarea, .loader, .answer-grid").count(), 0);
    await page.getByRole("button", { name: "سُؤال آخَرْ" }).click();
    assert.equal(await page.locator("textarea").inputValue(), "");
    await page.locator(".record-primary").click();
    await page.locator(".record-stage button").waitFor();
    assert.equal(await page.locator(".modal textarea").count(), 0);
  });
  await t.test("verifier ambiguity requires clarification", async t => {
    const page = await open(t, { status: "clarification_required", reason: "verifier_ambiguous", draft_id: "c".repeat(32) });
    await page.getByText("وضّح السؤال بكلمات أخرى قبل الإرسال.").waitFor();
    assert.ok(await page.getByText("تأكيد وإرسال السؤال").isDisabled());
  });
  await t.test("authorized library", async t => {
    const page = await open(t, success);
    await page.locator(".answer-grid").waitFor();
  });
  const pain = { ...success, response_type: "multiple_choice",
    options: ["براسي", "ببطني", "بظهري", "بمكان تاني"] };
  await t.test("multi selection survives review and reaches history", async t => {
    const page = await open(t, pain);
    const cards = page.locator(".answer-grid .choice-main");
    for (const index of [0, 1, 2, 2]) await cards.nth(index).click();
    assert.equal(await page.locator(".answer-grid [aria-pressed=true]").count(), 2);
    await page.locator(".composer button").last().click();
    await page.locator(".confirm-items").waitFor();
    assert.equal(await page.locator(".confirm-item").count(), 2);
    await page.locator(".confirm-actions button").first().click();
    await page.locator(".confirmed").waitFor();
    await page.goto(ask.replace("/patient/ask", "/patient/history"));
    assert.match(await page.locator(".history-row").first().innerText(), /براسي، وببطني/);
  });
  await t.test("switch bounce, held key and double activation never submit", async t => {
    const page = await open(t, pain, { single: true });
    await page.locator(".scan-select").focus();
    await page.keyboard.down("Space");
    await page.keyboard.down("Space");
    await page.keyboard.up("Space");
    await page.locator(".selected-count").waitFor();
    await page.keyboard.press("Space");
    await page.keyboard.press("Space");
    await page.locator(".selected-count").filter({ hasText: "2" }).waitFor();
    await page.keyboard.press("Space");
    await page.waitForTimeout(200);
    await page.keyboard.press("Space");
    await page.locator(".confirm-items").waitFor();
    assert.equal(await page.locator(".confirm-item").count(), 2);
    assert.equal(await page.locator(".confirmed").count(), 0);
  });
  await t.test("pending approval waits for reviewed options", async t => {
    const page = await open(t, pending);
    await page.getByText(/بانتظار مراجعة بشرية/).waitFor();
    assert.equal(await page.locator(".answer-grid").count(), 0);
    await page.locator(".answer-grid").waitFor();
  });
  await t.test("single switch can start a fresh question", async t => {
    const page = await open(t, { status: "unsupported", reason: "outside_scope" }, { single: true });
    await page.locator(".scan-focus").waitFor();
    await page.locator(".scanner-controls button").last().click();
    await page.locator(".scan-select").focus();
    await page.keyboard.press("Space");
    assert.equal(await page.locator("textarea").inputValue(), "");
  });
});

// Opt in with a synthetic Arabic WAV and its expected backend refusal reason.
// Chrome only substitutes the input device. All API calls go to the live server.
if (process.env.FAHMAK_VOICE_WAV) test("confirmed microphone replay exits the dialog", async t => {
  const file = require("node:path").resolve(process.env.FAHMAK_VOICE_WAV);
  const health = await (await fetch("http://127.0.0.1:8001/health")).json();
  assert.equal(health.mode, "classifier");
  assert.equal(health.dynamic_generation, "disabled");
  const browser = await chromium.launch({ channel: "chrome", headless: true, args: [
    "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
    "--use-file-for-fake-audio-capture=" + file + "%noloop",
  ] });
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.goto(ask);
  for (let attempt = 0; attempt < 2; attempt++) {
    await page.locator(".record-primary").click();
    await page.locator(".record-stage button").click();
    const live = page.locator(".record-stage p");
    await live.waitFor();
    await page.waitForTimeout(2000);
    const visible = await live.textContent();
    const [final, review, answer] = await Promise.all([
      ...["/transcribe", "/transcripts/review", "/responses/generate"].map(path =>
        page.waitForResponse(r => r.url().endsWith(path)).then(r => r.json())),
      page.locator(".record-stage .danger").click(),
    ]);
    assert.equal(final.raw_text, visible);
    assert.equal(review.review_status, "confirmed_unchanged");
    assert.equal(review.reviewed_text, visible);
    assert.equal(answer.reason, process.env.FAHMAK_VOICE_REASON || "generation_disabled");
    assert.equal(answer.allow_response_options, false);
    await page.getByText(unavailable).waitFor();
    assert.equal(await page.locator(".center-state .sub").innerText(), visible);
    assert.equal(await page.locator(".modal, textarea, .loader, .answer-grid").count(), 0);
    await page.getByRole("button", { name: "سُؤال آخَرْ" }).click();
    assert.equal(await page.locator("textarea").inputValue(), "");
  }
});
