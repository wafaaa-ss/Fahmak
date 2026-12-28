import { useEffect, useRef, useState } from "react";
import { prepareArabic, staticClip, staticDisplay, staticSpeech } from "../services/shamsAudio.js";

const arabic = /[\u0621-\u063a\u0641-\u064a]/u;

export function useArabicPresentation(texts) {
  const key = JSON.stringify(
    [...new Set(texts)].filter(
      (text) =>
        typeof text === "string" &&
        text.length <= 600 &&
        arabic.test(text) &&
        !staticClip(text),
    ),
  );
  const [prepared, setPrepared] = useState(null);
  const recent = useRef(new Map());
  useEffect(() => {
    const texts = JSON.parse(key);
    if (!texts.length) return;
    const pending = texts.filter((text) => !recent.current.has(text));
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 4000);

    async function load() {
      const results = new Map(recent.current);
      if (!pending.length) setPrepared({ key, results });
      while (pending.length && !controller.signal.aborted) {
        const batch = await prepareArabic(
          pending.splice(0, 24),
          controller.signal,
        );
        for (const entry of batch)
          results.set(entry.originalText, { ...entry, prepared: true });
        if (!controller.signal.aborted) {
          recent.current = new Map([...results].slice(-48));
          setPrepared({ key, results: new Map(results) });
        }
      }
    }

    load()
      .catch(() => {
        // The interface continues to show the original if the sidecar is unavailable.
      })
      .finally(() => clearTimeout(timeout));
    return () => {
      clearTimeout(timeout);
      controller.abort();
    };
  }, [key]);

  return (originalText) =>
    (prepared?.key === key && prepared.results.get(originalText)) || {
      originalText,
      displayText: staticDisplay(originalText),
      speechText: staticSpeech(originalText),
    };
}
