import { useEffect, useRef, useState } from "react";
import { Dialog } from "../common/Feedback.jsx";
import { ShamsMascot } from "../common/ShamsMascot.jsx";
import { Button } from "../common/Buttons.jsx";
import { createBrowserRecognition } from "../../services/speechRecognition.js";

export function VoiceRecorder({ onTranscript, onClose }) {
  const [phase, setPhase] = useState("idle");
  const [seconds, setSeconds] = useState(0);
  const [transcript, setTranscript] = useState("");
  const [error, setError] = useState("");
  const current = useRef(null);
  const recording = phase === "recording";
  const starting = phase === "starting";
  const processing = phase === "processing";

  useEffect(
    () => () => {
      const recognition = current.current;
      current.current = null;
      recognition?.abort();
    },
    [],
  );

  useEffect(() => {
    if (!recording) return;
    const started = Date.now();
    const timer = setInterval(() => {
      const elapsed = Math.floor((Date.now() - started) / 1000);
      setSeconds(elapsed);
      if (elapsed >= 30) {
        clearInterval(timer);
        stop();
      }
    }, 250);
    return () => clearInterval(timer);
  }, [recording]);

  function start() {
    if (current.current) return;
    setError("");
    setTranscript("");
    setSeconds(0);
    const recognition = createBrowserRecognition();
    if (!recognition) {
      setError(
        "التسجيل الصوتي غير متاح في هذا المتصفح. اكتب السؤال بدلاً من ذلك.",
      );
      return;
    }

    current.current = recognition;
    let latest = "";
    recognition.onstart = () => {
      if (current.current === recognition) setPhase("recording");
    };
    recognition.onresult = (event) => {
      if (current.current !== recognition) return;
      latest = Array.from(event.results, (result) => result[0].transcript)
        .join(" ")
        .trim();
      setTranscript(latest);
    };
    recognition.onerror = (event) => {
      if (current.current !== recognition) return;
      current.current = null;
      setPhase("idle");
      setError(
        event.error === "not-allowed" || event.error === "service-not-allowed"
          ? "تم رفض إذن الميكروفون. اسمح باستخدامه أو اكتب السؤال."
          : "تعذّر التعرّف على الصوت. جرّب مرة ثانية أو اكتب السؤال.",
      );
    };
    recognition.onend = () => {
      if (current.current !== recognition) return;
      current.current = null;
      setPhase("idle");
      if (latest) onTranscript(latest);
      else setError("ما التقطنا كلام واضح. أَعِد التَّسْجِيل أَو اُكْتُب السُّؤال.");
    };

    setPhase("starting");
    try {
      recognition.start();
    } catch {
      current.current = null;
      setPhase("idle");
      setError("تعذّر بدء التسجيل. اكتب السؤال.");
    }
  }

  function stop() {
    setPhase("processing");
    try {
      current.current?.stop();
    } catch {
      current.current = null;
      setPhase("idle");
      setError("تَعَذَّرَ إِيقاف التَّسْجِيل. جَرِّب مَرَّة تانْيَة.");
    }
  }

  function close() {
    onClose();
  }

  return (
    <Dialog title="سَجِّل سُؤالًا لِلْمَرِيض" onClose={close}>
      <div className="record-stage">
        <ShamsMascot
          mood={recording ? "listen" : processing ? "think" : "wait"}
          className="record-bird"
        />
        <h2>
          {recording
            ? "أَنا سامِعَك…"
            : processing
              ? "جارِي تَحْوِيل السُّؤال…"
              : "سَجِّل السُّؤال اللِّي بِدَّك المَرِيض يُجِيب عَلَيْه."}
        </h2>
        {recording && (
          <div className="waveform" aria-hidden="true">
            {Array.from({ length: 18 }, (_, index) => (
              <i
                key={index}
                style={{
                  height: 12 + ((index * 17) % 38),
                  animationDelay: (index % 5) * 0.13 + "s",
                }}
              />
            ))}
          </div>
        )}
        <div className="record-clock" dir="ltr">
          00:{String(seconds).padStart(2, "0")}
        </div>
        {recording && transcript && (
          <p className="live-transcript" aria-live="polite">
            {transcript}
          </p>
        )}
        {recording ? (
          <Button kind="danger" icon="Square" onClick={stop}>
            إِيقاف التَّسْجِيل وَعَرْض الخِيارات
          </Button>
        ) : (
          !processing && (
            <Button icon="Mic" onClick={start} disabled={starting}>
              {starting ? "فِي انْتِظار إِذْن المِيكْروفُون…" : "اِبْدَأ التَّسْجِيل"}
            </Button>
          )
        )}
        {processing && (
          <div className="loader" role="status" aria-label="جارِي تَحْوِيل السُّؤال">
            <i />
            <i />
            <i />
          </div>
        )}
      </div>
      {error && (
        <p className="error-box" role="alert">
          {error}
        </p>
      )}
      <Button className="full" kind="secondary" onClick={close}>
        إِلْغاء / كِتابَة السُّؤال
      </Button>
    </Dialog>
  );
}
