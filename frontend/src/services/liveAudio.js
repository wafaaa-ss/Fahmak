import { encodeWav } from "./audio.js";
import { requestJson } from "./communicationService.js";

export function joinWindow(previous, incoming) {
  const left = previous.trim().split(/\s+/u);
  const right = incoming.trim().split(/\s+/u);
  for (let n = Math.min(left.length, right.length); n > 0; n--) {
    if (left.slice(-n).join(" ") === right.slice(0, n).join(" "))
      return [...left, ...right.slice(n)].join(" ");
  }
  return [previous, incoming].filter(Boolean).join(" ");
}

// The worklet sends 100 ms frames. Activity gates previews only. All samples
// including quiet speech and pauses are retained for the independent final pass.
export function capture(session, update, failed, finish) {
  const pcm = new Float32Array(480000);
  let end = 0, start = 0, voiced = 0, sent = 0, pause = 0;
  let overlaps = false, peak = 0;
  let prefix = "", hypothesis = "", inFlight = false;
  const controller = new AbortController();
  session.cancel = () => controller.abort();

  async function preview() {
    if (session.stopping || controller.signal.aborted || inFlight || voiced <= sent) return;
    const quiet = end - voiced >= 4800;
    if (end - start < 12800 || (!quiet && end - sent < 16000)) return;
    inFlight = true;
    sent = voiced;
    const until = Math.min(end, start + 128000);
    const cut = pause > start + 32000 && pause <= until ? pause : 0;
    const boundary = cut || until;
    const body = new FormData();
    body.append("audio", encodeWav(pcm.subarray(start, boundary)), "preview.wav");
    try {
      const result = await requestJson("/transcribe/preview", {
        method: "POST", body, signal: controller.signal,
      }, 30000);
      if (session.stopping || controller.signal.aborted) return;
      if (typeof result.text !== "string") throw new Error();
      const next = overlaps ? joinWindow(prefix, result.text.trim())
        : [prefix, result.text.trim()].filter(Boolean).join(" ");
      const words = next.split(" ");
      const old = hypothesis.split(" ");
      let common = 0;
      while (common < words.length - 1 && words[common] === old[common]) common++;
      update({ text: next, stable: words.slice(0, common).join(" ") });
      hypothesis = next;
      if (cut || boundary - start >= 128000) {
        prefix = next;
        overlaps = !cut;
        start = boundary - (cut ? 0 : 32000);
        sent = boundary;
      }
    } catch {
      if (!controller.signal.aborted) failed();
      return;
    } finally {
      inFlight = false;
    }
    preview();
  }

  session.node.port.onmessage = ({ data }) => {
    if (controller.signal.aborted) return;
    if (data === null) {
      // A disconnected or muted input can still deliver quantization noise.
      if (peak <= 2 / 32768) return session.fail("لم يصل صوت واضح. تحقّق من الميكروفون وأعد التسجيل.");
      return finish(encodeWav(pcm.subarray(0, end)));
    }
    const frame = data.subarray(0, pcm.length - end);
    pcm.set(frame, end);
    end += frame.length;
    let energy = 0;
    for (const sample of frame) {
      peak = Math.max(peak, Math.abs(sample));
      energy += sample * sample;
    }
    // Skip long leading silence in previews, retaining 400 ms of pre-roll.
    if (energy > frame.length * 0.000025) {
      if (voiced <= start && end - start > 16000) start = end - 8000;
      voiced = end;
    } else if (voiced > start && end - voiced >= 4800) pause = end;
    preview();
  };
}
