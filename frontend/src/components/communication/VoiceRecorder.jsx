import { capture } from "../../services/liveAudio.js";
import { useEffect, useRef, useState } from "react";
import { Dialog } from "../common/Feedback.jsx";
import { ShamsMascot } from "../common/ShamsMascot.jsx";
import { Button } from "../common/Buttons.jsx";

export function VoiceRecorder({ onAudio, onClose, status, children }) {
  const [live, setLive] = useState({ text: "", stable: "" });
  const [phase, setPhase] = useState("idle");
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState("");
  const current = useRef(null);
  const upload = useRef(null);
  const recording = phase === "recording";
  const starting = phase === "starting";
  const processing = phase === "processing";

  useEffect(() => () => release(), []);

  function release() {
    const session = current.current;
    current.current = null;
    clearInterval(session?.timer);
    clearTimeout(session?.timeout);
    session?.cancel?.();
    session?.context?.close();
    session?.stream?.getTracks().forEach(track => track.stop());
  }

  async function start() {
    if (current.current) return;
    setError("");
    setSeconds(0);
    setLive({ text: "", stable: "" });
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
      const context = new AudioContext({ sampleRate: 16000 });
      session.context = context;
      await context.resume();
      await context.audioWorklet.addModule("/voice-capture.js");
      if (current.current !== session) return;
      if (context.sampleRate !== 16000) throw new Error("Unsupported sample rate");
      session.node = new AudioWorkletNode(context, "voice-capture", { channelCount: 1, channelCountMode: "explicit" });
      const fail = message => {
        if (current.current !== session) return;
        release();
        setLive({ text: "", stable: "" });
        setPhase("idle");
        setError(typeof message === "string" ? message : "تعذّر تسجيل الصوت. أعد المحاولة أو اكتب السؤال.");
      };
      session.node.onprocessorerror = fail;
      stream.getAudioTracks()[0].onended = fail;
      capture(session, value => {
        session.preview = value.text;
        setLive(value);
        setError("");
      }, () => setError("تعذّر تحديث النص. راجعه عند الانتهاء."), wav => {
        if (current.current !== session) return;
        release();
        onAudio(wav, true, session.visible, session.preview);
      });
      session.fail = fail;
      context.createMediaStreamSource(stream).connect(session.node).connect(context.destination);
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

  function stop(visible = "") {
    const session = current.current;
    if (!session?.node || session.stopping) return;
    session.stopping = true;
    session.visible = visible;
    clearInterval(session.timer);
    setPhase("processing");
    session.timeout = setTimeout(session.fail, 2000);
    session.node.port.postMessage("finish");
  }

  function close() {
    release();
    onClose();
  }

  return (
    <Dialog title="سَجِّل سُؤالًا لِلْمَرِيض" onClose={close}>
      {children || <div className="record-stage">
        <ShamsMascot
          mood={recording ? "listen" : processing ? "think" : "wait"}
          className="record-bird"
        />
        <h2>
          {recording
            ? "أَنا سامِعَك…"
            : processing
              ? status || "جارٍ تجهيز السؤال…"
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
        
        {live.text && <p dir="rtl" aria-live="polite"><strong>{live.stable}</strong>{live.text.slice(live.stable.length)}</p>}
        {recording && live.text && <Button kind="secondary" onClick={() => stop()}>إيقاف وتعديل النص</Button>}
        {recording ? (
          <Button kind="danger" icon="Square" onClick={() => stop(error ? "" : live.text)}>
            {live.text && !error ? "إنهاء وتأكيد النص الظاهر وإرساله" : "إيقاف التسجيل"}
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
      </div>}
      {!children && error && (
        <p className="error-box" role="alert">
          {error}
        </p>
      )}
      {!children && !recording && !processing && !starting && <>
        <input type="file" hidden accept="audio/*" ref={upload} onChange={event => {
          const file = event.target.files[0];
          event.target.value = "";
          if (file) { setPhase("processing"); onAudio(file); }
        }} />
        <Button className="full" kind="secondary" onClick={() => upload.current.click()}>
          رفع تسجيل صوتي
        </Button>
        <p className="sub small">حتى ٣٠ ثانية.</p>
      </>}
      <Button className="full" kind="secondary" onClick={close}>
        إِلْغاء / كِتابَة السُّؤال
      </Button>
    </Dialog>
  );
}
