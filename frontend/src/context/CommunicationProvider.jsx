import { useCallback, useEffect, useRef, useState } from "react";
import { defaultPreferences, makeId, nowIso } from "../data/communication.js";
import { CommunicationContext } from "./useCommunication.js";
import { localHistory } from "../services/communicationService.js";

const preferencesKey = "fahmak-access-v11";
function loadPreferences() {
  try {
    const saved = JSON.parse(localStorage.getItem(preferencesKey) || "{}");
    return { ...defaultPreferences, ...saved, autoAudio: false, audio: false };
  } catch {
    return { ...defaultPreferences };
  }
}

export function CommunicationProvider({ children }) {
  const [prefs, setPrefs] = useState(loadPreferences);
  const [patient, setPatient] = useState({ id: "local", name: "" });
  const [assessment, setAssessment] = useState({});
  const [draft, setDraft] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [history, setHistory] = useState(localHistory.list);
  const [activeId, setActiveId] = useState(null);
  const [notice, setNotice] = useState("");
  const [online, setOnline] = useState(navigator.onLine);
  const [audio, setAudio] = useState({ text: "", state: "idle" });
  const utterance = useRef(null);
  const audioSequence = useRef(0);
  const submitted = useRef(new Set());
  const active = sessions.find((session) => session.id === activeId);

  const stopAudio = useCallback(() => {
    audioSequence.current += 1;
    window.speechSynthesis?.cancel();
    utterance.current = null;
    setAudio({ text: "", state: "idle" });
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem(preferencesKey, JSON.stringify(prefs));
    } catch {
      // Preferences still apply when local storage is disabled.
    }
    document.body.classList.toggle("high", prefs.high);
    document.body.classList.toggle("large", prefs.large);
    document.body.classList.toggle("reduce-motion", prefs.reduced);
    document.body.classList.toggle("spaced", prefs.spacing);
    document.body.style.setProperty("--font-scale", prefs.font);
  }, [prefs]);

  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(""), 4500);
    return () => clearTimeout(timer);
  }, [notice]);

  useEffect(() => {
    const updateOnline = () => setOnline(navigator.onLine);
    window.addEventListener("online", updateOnline);
    window.addEventListener("offline", updateOnline);
    window.speechSynthesis?.getVoices();
    return () => {
      window.removeEventListener("online", updateOnline);
      window.removeEventListener("offline", updateOnline);
      stopAudio();
    };
  }, [stopAudio]);

  const play = useCallback(
    (text, quiet = false, callbacks = {}) => {
      if (!text) return false;
      stopAudio();
      const sequence = audioSequence.current;
      const synth = window.speechSynthesis;
      const onError = () => {
        if (sequence !== audioSequence.current) return;
        utterance.current = null;
        setAudio({ text, state: "error" });
        callbacks.onError?.();
        if (!quiet)
          setNotice("الصوت العربي غير متوفر على جهازك. النص والرموز متاحان.");
      };
      if (!synth || !window.SpeechSynthesisUtterance) {
        onError();
        return false;
      }

      const voices = synth.getVoices();
      const voice =
        voices.find(({ lang }) => /^ar[-_]PS$/i.test(lang)) ??
        voices.find(({ lang }) => /^ar[-_](JO|LB)$/i.test(lang)) ??
        voices.find(({ lang }) => /^ar([-_]|$)/i.test(lang));
      if (voices.length && !voice) {
        onError();
        return false;
      }
      const speech = new SpeechSynthesisUtterance(text);
      if (voice) speech.voice = voice;
      speech.lang = voice?.lang ?? "ar-PS";
      speech.rate = prefs.rate;
      speech.pitch = 1.04;
      utterance.current = speech;
      speech.onstart = () => {
        if (sequence !== audioSequence.current) return;
        setAudio({ text, state: "playing" });
        callbacks.onStart?.();
      };
      speech.onboundary = (event) => {
        if (sequence === audioSequence.current) callbacks.onBoundary?.(event);
      };
      speech.onend = () => {
        if (sequence !== audioSequence.current) return;
        utterance.current = null;
        setAudio({ text: "", state: "idle" });
        callbacks.onEnd?.();
      };
      speech.onerror = onError;
      try {
        synth.speak(speech);
        return true;
      } catch {
        onError();
        return false;
      }
    },
    [prefs.rate, stopAudio],
  );

  function updatePatient(id, update) {
    setPatient((current) =>
      current.id === id ? { ...current, ...update } : current,
    );
  }

  function createSession(questionData) {
    const session = {
      ...questionData,
      id: makeId(),
      patientId: patient.id,
      createdAt: nowIso(),
      status: "awaiting",
    };
    setSessions((current) => [
      session,
      ...current.map((previous) =>
        ["awaiting", "selected"].includes(previous.status)
          ? { ...previous, status: "cancelled" }
          : previous,
      ),
    ]);
    setDraft((current) => (current?.type === "question" ? null : current));
    setActiveId(session.id);
    return session;
  }

  function updateSession(id, update) {
    setSessions((current) =>
      current.map((session) =>
        session.id === id ? { ...session, ...update } : session,
      ),
    );
  }

  async function submitDraft(message) {
    if (
      !message ||
      draft?.id !== message.id ||
      submitted.current.has(message.id)
    )
      return null;
    const session =
      message.type === "question"
        ? sessions.find(({ id }) => id === message.sessionId)
        : null;
    if (
      message.type === "question" &&
      !["selected", "awaiting"].includes(session?.status)
    )
      return null;

    submitted.current.add(message.id);
    try {
      const record = await localHistory.confirm({
        id: message.id,
        patientId: patient.id,
        kind: message.type,
        text: message.text,
        options: message.items,
        urgent: Boolean(message.urgent),
        ...(session && { sessionId: session.id, question: session.question }),
      });
      if (session) {
        updateSession(session.id, { status: "confirmed", answer: record });
        setActiveId((id) => (id === session.id ? null : id));
      }
      setHistory(localHistory.list());
      return record;
    } catch {
      submitted.current.delete(message.id);
      setNotice("ما قدرنا نسجّل الرسالة. جرّب مرة ثانية، أو اعرضها مباشرة.");
      return null;
    }
  }

  return (
    <CommunicationContext.Provider
      value={{
        prefs,
        setPrefs,
        patient,
        updatePatient,
        assessment,
        setAssessment,
        draft,
        setDraft,
        sessions,
        active,
        setActiveId,
        createSession,
        updateSession,
        history,
        submitDraft,
        notice,
        setNotice,
        online,
        audio,
        play,
        stopAudio,
      }}
    >
      {children}
    </CommunicationContext.Provider>
  );
}
