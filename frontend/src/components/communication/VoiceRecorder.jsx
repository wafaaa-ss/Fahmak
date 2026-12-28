import { useEffect, useRef, useState } from "react";
import { Dialog } from "../common/Feedback.jsx";
import { ShamsMascot } from "../common/ShamsMascot.jsx";
import { Button } from "../common/Buttons.jsx";

export function VoiceRecorder({ onAudio, onClose }) {
  const [phase, setPhase] = useState("idle");
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState("");
  const current = useRef(null);
  const recording = phase === "recording";
  const starting = phase === "starting";
  const processing = phase === "processing";

  useEffect(() => () => release(), []);

  function release() {
    const session = current.current;
    current.current = null;
    clearInterval(session?.timer);
    session?.stream?.getTracks().forEach(track => track.stop());
  }

  async function start() {
    if (current.current) return;
    setError("");
    setSeconds(0);
    setPhase("starting");
    const session = {};
    current.current = session;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (current.current !== session) {
        stream.getTracks().forEach(track => track.stop());
        return;
      }
      session.stream = stream;
      const recorder = new MediaRecorder(stream);
      session.recorder = recorder;
      const chunks = [];
      recorder.ondataavailable = event => chunks.push(event.data);
      recorder.onerror = () => {
        if (current.current !== session) return;
        release();
        setPhase("idle");
        setError("تعذّر تسجيل الصوت. ارفع ملفًا أو اكتب السؤال.");
      };
      recorder.onstop = () => {
        if (current.current !== session) return;
        release();
        onAudio(new Blob(chunks, { type: recorder.mimeType }), true);
      };
      recorder.start();
      setPhase("recording");
      const started = performance.now();
      session.timer = setInterval(() => {
        const elapsed = Math.floor((performance.now() - started) / 1000);
        setSeconds(Math.min(elapsed, 30));
        if (elapsed >= 30) stop();
      }, 200);
    } catch (e) {
      if (current.current !== session) return;
      release();
      setPhase("idle");
      setError(e.name === "NotAllowedError" ? "تَمّ رَفْض إِذْن الْمِيكْرُوفُون. اِسْمَح بِاسْتِخْدام المِيكْرُوفُون أَو اُكْتُب السُّؤَال." :
        "التَّسْجِيل مِش مُتاح هَلَّق. اِرْفَع تَسْجِيل أَو اُكْتُب السُّؤَال.");
    }
  }

  function stop() {
    const session = current.current;
    if (session?.recorder?.state !== "recording") return;
    clearInterval(session.timer);
    setPhase("processing");
    session.recorder.stop();
  }

  function close() {
    release();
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
        
        {recording ? (
          <Button kind="danger" icon="Square" onClick={stop}>
            إِيقاف التَّسْجِيل وَمُراجَعَة النَّصّ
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
