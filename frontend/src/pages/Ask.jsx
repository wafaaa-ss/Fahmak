import { guidance } from "../data/guidance.js";
import * as React from "react";
import { useLocation, useNavigate } from "react-router";
import { useCommunication } from "../context/useCommunication.js";
import { processQuestion } from "../services/questionService.js";
import { exampleQuestions } from "../data/communication.js";
import { PageHeading, Panel } from "../components/common/Feedback.jsx";
import {
  GuidanceBubble,
  ShamsMascot,
} from "../components/common/ShamsMascot.jsx";
import { Button, AudioButton } from "../components/common/Buttons.jsx";
import { Icon } from "../components/ui/Icon.jsx";
import { VoiceRecorder } from "../components/communication/VoiceRecorder.jsx";
function Ask() {
  const { createSession, history, stopAudio } = useCommunication(),
    navigate = useNavigate(),
    clarificationId = useLocation().state?.clarificationId,
    [question, setQuestion] = React.useState(
      () => history.find(({ id }) => id === clarificationId)?.question ?? "",
    ),
    [phase, setPhase] = React.useState("compose"),
    [error, setError] = React.useState(""),
    [showRecorder, setShowRecorder] = React.useState(!1),
    request = React.useRef(null),
    submitting = React.useRef(!1);
  React.useEffect(
    () => () => {
      var G;
      return (G = request.current) == null ? void 0 : G.abort();
    },
    [],
  );
  async function submitQuestion(G = question) {
    var oe;
    const P = String(G || "");
    if (!P.trim() || submitting.current) return;
    ((submitting.current = !0), (oe = request.current) == null || oe.abort());
    const ee = new AbortController();
    ((request.current = ee),
      setQuestion(P),
      setShowRecorder(!1),
      stopAudio(),
      setPhase("processing"),
      setError(""));
    try {
      const k = await processQuestion(P, ee.signal);
      if (ee.signal.aborted) return;
      const session = createSession(k);
      navigate("/patient/question", {
        replace: Boolean(clarificationId),
        state: { sessionId: session.id },
      });
    } catch (k) {
      if (ee.signal.aborted || k.name === "AbortError") return;
      (setPhase("error"),
        setError(
          k.message === "clinical-question"
            ? "هَاد السُّؤال بِحْتاج تَواصُل مُباشِر مَع الطّاقِم. فاهمك لا يُقَدِّم قَرارات تَشْخِيصِيَّة أَو عِلاجِيَّة."
            : k.message === "backend-contract-unavailable"
              ? "مَا قِدِرْنا نْحَضِّر خِيارات. جَرِّب سُؤال مِن الأَمْثِلَة."
              : k.message === "invalid-backend-response"
                ? "مَا لَقِينا خِيارات مُناسِبَة. جَرِّب مَرَّة تانْيَة."
                : k.message === "offline"
                  ? "الاتِّصال غَيْر مُتاح. جَرِّب لَمَّا يِرْجَع."
                  : "مَا قِدِرْنا نِحَضِّر خِيارات مُناسِبَة. جَرِّب تْعِيد السُّؤال أَو تْعَدِّلُه.",
        ));
    } finally {
      request.current === ee && (submitting.current = !1);
    }
  }
  function cancelRequest() {
    var G;
    ((G = request.current) == null || G.abort(),
      (submitting.current = !1),
      setPhase("compose"));
  }
  return (
    <>
      <PageHeading
        title="وَجِّه سُؤالًا لِلْمَرِيض"
        sub="لِلطّاقِم أَو المُرافِق: سَجِّل سُؤالًا أَو اُكْتُبُه، وَالمَرِيض بِجاوِب مِن الخِيارات."
        back="/patient/home"
      />
      {phase === "compose" && (
        <>
          <GuidanceBubble
            mood="listen"
            {...guidance.ask}
          />
          <div className="ask-grid">
            <Panel>
              <Button
                className="full record-primary"
                icon="Mic"
                onClick={() => {
                  (stopAudio(), setShowRecorder(!0));
                }}
              >
                {"سَجِّل سُؤالًا بِصَوْتِك"}
              </Button>
              <label className="field mt">
                {"أَو اُكْتُب السُّؤال"}
                <textarea
                  className="large-input"
                  value={question}
                  onChange={(G) => setQuestion(G.target.value)}
                  placeholder="مِثال: شُو اللِّي مُضايِقَك هَسَّا؟"
                  aria-label="السُّؤال لِلْمَرِيض"
                />
              </label>
              <div className="row wrap">
                <Button
                  className="grow"
                  icon="Sparkles"
                  disabled={!question.trim()}
                  onClick={() => submitQuestion()}
                >
                  {"اِعْرِض خِيارات الإِجابَة"}
                </Button>
                {question.trim() && <AudioButton text={question} />}
              </div>
              <p className="sub small">
                <Icon name="ShieldCheck" size={17} />
                {" لِلتَّواصُل فَقَط، وَلَيْس لِلتَّشْخِيص أَو العِلاج."}
              </p>
            </Panel>
            <Panel>
              <h3>{"أَمْثِلَة جاهِزَة"}</h3>
              <p className="sub">{"اِخْتَر سُؤالًا لِتَجْرِبَة الخِيارات مُباشَرَةً."}</p>
              <div className="sample-list">
                {exampleQuestions.map((G) => (
                  <button onClick={() => submitQuestion(G)} key={G}>
                    {G}
                    <Icon name="MessageCircle" size={17} />
                  </button>
                ))}
              </div>
            </Panel>
          </div>
        </>
      )}
      {phase === "processing" && (
        <Panel className="center-state processing" aria-live="polite">
          <ShamsMascot mood="think" className="center-bird" />
          <h1>{"بَحَضِّر خِيارات مُناسِبَة…"}</h1>
          <div className="loader">
            <i />
            <i />
            <i />
          </div>
          <Button kind="secondary" onClick={cancelRequest}>
            {"إِلْغاء"}
          </Button>
        </Panel>
      )}
      {phase === "error" && (
        <Panel className="center-state">
          <ShamsMascot mood="clarify" className="center-bird" />
          <h2>{"خَلِّينا نِجَرِّب مَرَّة تانْيَة."}</h2>
          <p role="alert">{error}</p>
          <div className="row wrap">
            <Button icon="RotateCcw" onClick={() => submitQuestion()}>
              {"إِعادَة المُحاوَلَة"}
            </Button>
            <Button kind="secondary" onClick={cancelRequest}>
              {"عَدِّل السُّؤال"}
            </Button>
          </div>
        </Panel>
      )}
      {showRecorder && (
        <VoiceRecorder
          onTranscript={submitQuestion}
          onClose={() => setShowRecorder(!1)}
        />
      )}
    </>
  );
}
export { Ask };
