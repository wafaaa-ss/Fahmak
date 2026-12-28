import { clips, speechOverrides, welcome } from "../data/shamsAudio.json";


const idle = { text: "", state: "idle" };
const loopbackHosts = new Set(["localhost", "127.0.0.1", "[::1]"]);
const localTts = import.meta.env.VITE_TTS_BASE_URL?.trim();

function ttsEndpoint(operation) {
  const base = new URL(localTts, window.location.origin);
  if (
    (!loopbackHosts.has(base.hostname) && base.protocol !== "https:") ||
    !["http:", "https:"].includes(base.protocol) ||
    base.username ||
    base.password ||
    base.search ||
    base.hash
  ) {
    throw new Error("A secure TTS endpoint is required.");
  }
  return new URL(
    `${base.pathname.replace(/\/$/, "")}/${operation}`,
    base.origin,
  );
}

const canonical = (text) => text.normalize("NFC").trim().replace(/\s+/gu, " ");
const unmarked = (text) =>
  text.normalize("NFC").replace(/[\u064b-\u0652\u0670]/gu, "");

// Resolve only reviewed, unambiguous unmarked requests. Never strip a user's
// supplied vowels to force a match against a different reading.
const publicForms = new Set([
  "شو بدك؟", "بدي مي", "بدي أرتاح", "بدي الممرض", "وين بتحس بالوجع؟",
  "بدك مي ولا أكل؟", "مش فاهم السؤال", "ولا واحد", "الثنين مع بعض",
  "هيك قصدك؟", "ما في وجع", "بدي أغير الجواب", "قديش الوجع؟",
]);
const aliases = new Map();
for (const key of Object.keys(clips)) {
  const bare = unmarked(key);
  if (publicForms.has(bare)) aliases.set(bare, key);
}
if (aliases.has("بدك مي ولا أكل؟"))
  aliases.set("بدك مي ولا اكل؟", aliases.get("بدك مي ولا أكل؟"));

export function staticDisplay(text) {
  return typeof text === "string" ? aliases.get(canonical(text)) ?? text : text;
}

export function staticClip(text) {
  const key = canonical(staticDisplay(text));
  return Object.hasOwn(clips, key) ? clips[key] : undefined;
}

const clipUrl = (name) => `${import.meta.env.BASE_URL}audio/shams/${name}`;

export function staticSpeech(text) {
  if (typeof text !== "string") return text;
  const key = canonical(staticDisplay(text));
  return Object.hasOwn(speechOverrides, key) ? speechOverrides[key] : staticDisplay(text);
}

function postTts(operation, payload, signal) {
  return fetch(ttsEndpoint(operation), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    cache: "no-store",
    credentials: "omit",
    redirect: "error",
    signal,
  });
}

export async function prepareArabic(texts, signal) {
  if (!localTts) return [];
  const response = await postTts("prepare", { texts }, signal);
  if (!response.ok) throw new Error("Local Arabic preparation unavailable.");
  const result = await response.json();
  if (!Array.isArray(result.texts)) return [];
  return result.texts.filter((entry, index) => {
    const original = texts[index];
    // Only this complete food choice permits the missing hamza to be restored.
    const expected = typeof original === "string"
      ? original.replace(/^(\s*بدك مي ولا )اكل([؟?]?\s*)$/u, "$1أكل$2")
      : "";
    return (
      entry &&
      typeof original === "string" &&
      entry.originalText === original &&
      [entry.displayText, entry.speechText].every(
        (text) =>
          typeof text === "string" && unmarked(text) === unmarked(expected),
      )
    );
  });
}

export function createShamsAudio(onState) {
  let media;
  let active;
  let playbackRate = 1;
  // Bounded, memory-only cache. Clear on route changes, even during playback.
  const recent = new Map();
  function forget() {
    for (const entry of recent.values()) clearTimeout(entry.expiry);
    recent.clear();
  }

  function remember(key, wav) {
    if (recent.size >= 16) {
      const oldest = recent.keys().next().value;
      clearTimeout(recent.get(oldest).expiry);
      recent.delete(oldest);
    }
    const expiry = setTimeout(() => recent.delete(key), 90000);
    recent.set(key, { wav, expiry });
  }

  function setRate(rate) {
    const preferredRate = Number.isFinite(rate) && rate >= 0.5 && rate <= 2 ? rate : 1;
    // Always derive from the preference, including live updates during narration.
    playbackRate = active?.welcome ? preferredRate * 0.95 : preferredRate;
    if (media) media.playbackRate = playbackRate;
  }

  function release() {
    if (!active) return;
    const run = active;
    active = null;
    run.onInterrupt?.();
    run.controller.abort();
    clearTimeout(run.timeout);
    clearTimeout(run.retry);
    clearTimeout(run.start);
    cancelAnimationFrame(run.frame);
    media.pause();
    media.removeAttribute("src");
    media.load();
    if (run.objectUrl) URL.revokeObjectURL(run.objectUrl);
  }

  function stop() {
    release();
    onState(idle);
  }

  function play(value, rate, callbacks) {
    const text = canonical(callbacks.spoken?.speechText ?? value);
    if (!text) return;

    if (active?.value === value && !active.started) {
      // Keep the in-flight synthesis. A second press must not enqueue it again.
      return;
    }
    const switching = active && !active.started;
    release();
    if (switching) media = undefined;
    media ??= new Audio();
    const run = { value, welcome: callbacks.welcome, onInterrupt: callbacks.onInterrupt, controller: new AbortController() };
    active = run;
    const { signal } = run.controller;
    const filename =
      callbacks.welcome ? welcome.filename : staticClip(value) ?? staticClip(callbacks.spoken?.displayText ?? value);
    const notify = (state) => onState({ text: value, state });

    function fail(error) {
      if (active !== run) return;
      run.onInterrupt = null;
      release();
      notify("error");
      callbacks.onError?.(
        error?.name === "NotAllowedError"
          ? "blocked"
          : filename
            ? "static"
            : "service",
      );
    }

    function progress() {
      if (
        active === run &&
        Number.isFinite(media.duration) &&
        media.duration > 0
      ) {
        const fraction = media.currentTime / media.duration;
        if (callbacks.welcome) {
          // Follow model word onsets, including during rate changes or buffering.
          // Avoid rendering the whole page on every animation frame.
          const word = run.starts.findLastIndex((start) => start <= fraction);
          if (word !== run.word) {
            run.word = word;
            callbacks.onProgress?.(fraction);
          }
        } else callbacks.onProgress?.(fraction);
      }
    }

    function followWelcome() {
      if (active !== run) return;
      progress();
      run.frame = requestAnimationFrame(followWelcome);
    }
    if (callbacks.welcome) run.starts = welcome.wordStarts.flat();

    async function begin(src) {
      if (active !== run) return;
      run.fallingBack = false;
      run.src = src;
      clearTimeout(run.timeout);
      run.timeout = setTimeout(fail, 12_000);
      media.src = src;
      media.playbackRate = playbackRate;
      media.preservesPitch = true;
      try {
        await media.play();
      } catch (error) {
        // A media error event may already have started the retry.
        if (active === run && run.src === src && !run.fallingBack) mediaFailure(error);
      }
    }

    function mediaFailure(error) {
      if (active !== run) return;
      if (filename && !run.dynamic && !run.retried && !run.started && error?.name !== "NotAllowedError") {
        run.retried = true;
        begin(clipUrl(filename) + "?retry=1").catch(fail);
      } else if (filename && localTts && !run.started && !run.dynamic &&
                 !callbacks.welcome && error?.name !== "NotAllowedError") {
        run.fallingBack = true;
        synthesize();
      } else fail(error);
    }

    media.addEventListener(
      "playing",
      () => {
        if (active !== run) return;
        clearTimeout(run.timeout);
        run.timeout = setTimeout(fail, 180_000);
        notify("playing");
        if (!run.started) {
          run.started = true;
          callbacks.onStart?.();
          if (callbacks.welcome) followWelcome();
        }
        progress();
      },
      { signal },
    );
    media.addEventListener("timeupdate", progress, { signal });
    media.addEventListener("error", () => {
      if (media.error && !run.fallingBack) mediaFailure(media.error);
    }, { signal });
    media.addEventListener(
      "ended",
      () => {
        if (active !== run) return;
        run.onInterrupt = null;
        release();
        onState(idle);
        callbacks.onEnd?.();
      },
      { signal },
    );

    setRate(rate);
    notify("loading");
    if (filename) {
      begin(clipUrl(filename)).catch(fail);
      return;
    }

    synthesize();

    function synthesize() {
      run.dynamic = true;
      clearTimeout(run.timeout);
      if (!localTts) return fail();
      const prepared = callbacks.spoken?.prepared === true;
      function playBlob(wav) {
        if (active !== run) return;
        run.objectUrl = URL.createObjectURL(wav);
        begin(run.objectUrl).catch(fail);
      }
      const cacheKey = JSON.stringify([text, prepared]);
      if (recent.has(cacheKey)) {
        playBlob(recent.get(cacheKey).wav);
        return;
      }
      run.timeout = setTimeout(fail, Math.min(60_000, 20_000 + text.length * 150));
      async function requestAudio(attempt = 0) {
        try {
          const response = await postTts("synthesize", { text, prepared }, signal);
          if (!response.ok && ![408, 429, 502, 503, 504].includes(response.status)) {
            fail();
            return;
          }
          if (!response.ok || response.headers.get("content-type")?.split(";")[0] !== "audio/wav") {
            throw new Error("Nabra unavailable");
          }
          const wav = await response.blob();
          if (wav.size <= 44) throw new Error("Empty WAV");
          if (signal.aborted) return;
          remember(cacheKey, wav);
          playBlob(wav);
        } catch (error) {
          if (signal.aborted) return;
          if (attempt >= 2) return fail(error);
          run.retry = setTimeout(() => requestAudio(attempt + 1), attempt ? 1200 : 400);
        }
      }
      // Skip intermediate selections during a rapid series of button presses.
      run.start = setTimeout(requestAudio, switching ? 150 : 45);
    }
  }

  return { play, stop, setRate, forget };
}
