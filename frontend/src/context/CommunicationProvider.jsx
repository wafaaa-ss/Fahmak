import { useCallback, useEffect, useRef, useState } from "react";
import { defaultPreferences, makeId, nowIso } from "../data/communication.js";
import { CommunicationContext } from "./useCommunication.js";
import { localHistory } from "../services/communicationService.js";
import { createShamsAudio } from "../services/shamsAudio.js";

const preferencesKey = "fahmak-access-v11";
function loadPreferences() {
  try {
    const saved = JSON.parse(localStorage.getItem(preferencesKey) || "{}");
    delete saved.name;
    delete saved.patientName;
    return { ...defaultPreferences, ...saved, autoAudio: false, audio: false };
  } catch {
    return { ...defaultPreferences };
  }
}

export function CommunicationProvider({ children }) {
  const [prefs, setPrefs] = useState(loadPreferences);
  const patient = { id: "local" };
  const [assessment, setAssessment] = useState({});
  const [draft, setDraft] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [history, setHistory] = useState(localHistory.list);
  const [activeId, setActiveId] = useState(null);
  const [notice, setNotice] = useState("");
  const [online, setOnline] = useState(navigator.onLine);
  const [audio, setAudio] = useState({ text: "", state: "idle" });
  const [player] = useState(() => createShamsAudio(setAudio));
  const submitted = useRef(new Set());
  const active = sessions.find((session) => session.id === activeId);

  const stopAudio = player.stop;

  useEffect(() => {
    player.setRate(prefs.rate);
  }, [player, prefs.rate]);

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
    return () => {
      window.removeEventListener("online", updateOnline);
      window.removeEventListener("offline", updateOnline);
      stopAudio();
    };
  }, [stopAudio]);

  const play = useCallback(
    (text, quiet = false, callbacks = {}) => {
      player.play(text, prefs.rate, {
        ...callbacks,
        onError: (kind) => {
          callbacks.onError?.();
          if (quiet) return;
          setNotice(
            kind === "blocked"
              ? "لِسَماع الصَّوْت، اِضْغَط زِرّ السَّمّاعَة مَرَّة تانْيَة."
              : kind === "service"
                ? "الصَّوْت مِش مُتاح هَلَّق. جَرِّب زِرّ السَّمّاعَة مَرَّة تانْيَة."
                : "مَا قِدِرْنا نِشَغِّل الصَّوْت. جَرِّب تِضْغَط زِرّ السَّمّاعَة مَرَّة تانْيَة.",
          );
        },
      });
    },
    [player, prefs.rate],
  );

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
        ...(session && {
          sessionId: session.id,
          question: session.question,
          originalText: session.originalText,
          answerSource: message.items.some(({ id }) => id === "none" || id === "clarify")
            ? "patient_action"
            : session.answerSource,
        }),
      });
      if (session) {
        updateSession(session.id, { status: "confirmed", answer: record });
        setActiveId((id) => (id === session.id ? null : id));
      }
      setHistory(localHistory.list());
      return record;
    } catch {
      submitted.current.delete(message.id);
      setNotice("مَا قِدِرْنا نِسَجِّل الرِّسالَة. جَرِّب مَرَّة ثانْيَة، أَو اِعْرِضْها مُباشَرَة.");
      return null;
    }
  }

  return (
    <CommunicationContext.Provider
      value={{
        prefs,
        setPrefs,
        patient,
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
        clearAudioCache: player.forget,
      }}
    >
      {children}
    </CommunicationContext.Provider>
  );
}
