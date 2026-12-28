import test from "node:test";
import assert from "node:assert/strict";
import { capture, joinWindow } from "../src/services/liveAudio.js";

test("merge only a matching suffix and preserve intentional repeats", () => {
  assert.equal(joinWindow("وين الوجع عندك", "الوجع عندك اليوم"), "وين الوجع عندك اليوم");
  assert.equal(joinWindow("لا لا", "لا تشرب"), "لا لا تشرب");
});

test("quiet frames stay in the final WAV and previews cannot queue up", async t => {
  const session = { node: { port: {} } };
  let resolve, final, updates = 0;
  const fetch = t.mock.method(globalThis, "fetch", () => new Promise(done => { resolve = done; }));
  capture(session, () => updates++, assert.fail, wav => { final = wav; });
  const frame = level => session.node.port.onmessage({ data: new Float32Array(1600).fill(level) });
  for (let i = 0; i < 15; i++) frame(0);
  assert.equal(fetch.mock.callCount(), 0);
  for (let i = 0; i < 30; i++) frame(0.05);
  assert.equal(fetch.mock.callCount(), 1);
  session.stopping = true;
  session.node.port.onmessage({ data: null });
  assert.equal(final.size, 44 + 45 * 3200);
  resolve(Response.json({ text: "late" }));
  await new Promise(done => setTimeout(done, 0));
  assert.equal(updates, 0);
  session.cancel();
});

test("quantization noise cannot create a transcript", () => {
  let error;
  const session = { node: { port: {} }, fail: message => { error = message; } };
  capture(session, assert.fail, assert.fail, assert.fail);
  session.node.port.onmessage({ data: new Float32Array(1600).fill(1 / 32768) });
  session.node.port.onmessage({ data: null });
  assert.match(error, /الميكروفون/);
  session.cancel();
});
