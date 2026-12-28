import * as React from "react";
import { useLocation, useNavigate } from "react-router";
import { useCommunication } from "../context/useCommunication.js";
import { transcribe, generate, checkReview, authorizedSession } from "../services/questionService.js";
import { toWav } from "../services/audio.js";
import { PageHeading, Panel } from "../components/common/Feedback.jsx";
import {
  GuidanceBubble,
  ShamsMascot,
} from "../components/common/ShamsMascot.jsx";
import { Button, AudioButton } from "../components/common/Buttons.jsx";
import { Icon } from "../components/ui/Icon.jsx";
import { VoiceRecorder } from "../components/communication/VoiceRecorder.jsx";
const examples = ["بدك تشرب مي؟", "وين بتحس بوجع؟", "بدك مي باردة ولا عادية؟"];

function pause(signal) {
  return new Promise((resolve, reject) => {
    const abort = () => { clearTimeout(timer); reject(signal.reason); };
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", abort);
      resolve();
    }, 4000);
    signal.addEventListener("abort", abort, { once: true });
  });
}

export function Ask() {
  const { createSession, history, stopAudio } = useCommunication();
  const navigate = useNavigate();
  const previous = useLocation().state?.clarificationId;
  const [question, setQuestion] = React.useState(
    () => history.find(item => item.id === previous)?.question ?? "");
  const [draft, setDraft] = React.useState(null);
  const [phase, setPhase] = React.useState("compose");
  const [error, setError] = React.useState("");
  const [showRecorder, setShowRecorder] = React.useState(false);
  const [pending, setPending] = React.useState(null);
  const request = React.useRef(null);
  const upload = React.useRef(null);
  React.useEffect(() => () => request.current?.abort(), []);

  function abandon() {
    request.current?.abort();
    request.current = null;
    setPending(null);
    setDraft(null);
    setQuestion("");
    setPhase("compose");
    setError("");
    stopAudio();
  }

  async function run(task) {
    if (request.current) return;
    stopAudio();
    setError("");
    const controller = new AbortController();
    request.current = controller;
    try {
      await task(controller.signal);
    } catch (e) {
      if (!controller.signal.aborted) {
        setError(e.message);
        setPhase("error");
      }
    } finally {
      if (request.current === controller) request.current = null;
    }
  }

  function receiveAudio(file, recorded = false) {
    setShowRecorder(false);
    run(async signal => {
      setPhase("transcribing");
      const wav = await toWav(file, recorded);
      signal.throwIfAborted();
      const result = await transcribe(wav, signal);
      signal.throwIfAborted();
      setDraft(result);
      setQuestion(result.text);
      setPhase("compose");
    });
  }

  function submit(resume = null) {
    const text = question.trim();
    if (!text) return;
    run(async signal => {
      let result;
      let review = resume;
      if (!review) {
        setPhase("processing");
        result = await generate(text, draft, signal);
        signal.throwIfAborted();
        if (result.status === "review_required" && result.review_id) {
          review = { id: result.review_id, until: Date.now() + 600000 };
          setPending(review);
        }
      }
      if (review) {
        setPhase("waiting");
        while (true) {
          if (Date.now() >= review.until) {
            setPending(null);
            throw new Error("انتهت مدة المراجعة. ابدأ سؤالًا جديدًا.");
          }
          await pause(signal);
          result = await checkReview(review.id, signal);
          signal.throwIfAborted();
          if (result.status !== "review_required") break;
          if (result.review_id !== review.id) throw new Error("تعذّر مطابقة المراجعة.");
        }
        setPending(null);
      }
      if (result.status === "clarification_required") {
        setPhase("clarify");
        return;
      }
      if (result.status === "unsupported" || result.status === "review_required") {
        setPhase(result.status);
        return;
      }
      const session = createSession(authorizedSession(result, text));
      navigate("/patient/question", { replace: Boolean(previous), state: { sessionId: session.id } });
    });
  }

  const busy = {
    transcribing: "جارٍ تحويل الصوت إلى نص. قد يستغرق تحميل النموذج على الجهاز عدة دقائق.",
    processing: "جارٍ تجهيز خيارات الإجابة…",
    waiting: "بانتظار مراجعة بشرية. ستظهر الخيارات هنا بعد الموافقة فقط.",
  };
  const messages = {
    clarify: "لم يتّضح السؤال أو لم تُعتمد خياراته. أعد صياغته بشكل أبسط.",
    unsupported: "هذا السؤال خارج نطاق فاهمك. تواصل مع الطاقم مباشرة.",
    review_required: "التوليد أو المراجعة غير متاحين لهذا السؤال حاليًا.",
    error,
  };
  const needsEdit = draft?.decision === "CLARIFY" && question.trim() === draft.raw_text.trim();

  return <>
    <PageHeading title="وَجِّه سُؤالًا لِلْمَرِيض"
      sub="للطاقم أو المرافق • راجع السؤال أولًا، والمريض يختار إجابته بنفسه." back="/patient/home" />
    {phase === "compose" ? <>
      <GuidanceBubble mood="listen" text={draft ? "هيك كان سؤالك؟" : "شُو حابِب تِسْأَل المَرِيض؟"}
        sub={draft ? "قارن النص بالتسجيل وصحّحه قبل التأكيد." : "سجّل صوتك أو ارفع تسجيلًا أو اكتب سؤالك."} />
      <div className="ask-grid">
        <Panel>
          {!draft && <>
            <Button className="full record-primary" icon="Mic"
              onClick={() => { stopAudio(); setShowRecorder(true); }}>سَجِّل سُؤالًا بِصَوْتِك</Button>
            <input type="file" hidden accept="audio/*" ref={upload} onChange={event => {
              const file = event.target.files[0];
              event.target.value = "";
              if (file) receiveAudio(file);
            }} />
            <Button className="full mt" kind="secondary" onClick={() => upload.current.click()}>رفع تسجيل صوتي</Button>
            <p className="sub small">حتى ٣٠ ثانية • يُحوَّل الصوت إلى WAV على جهازك.</p>
          </>}
          {draft && <div className="transcript-original">
            <strong>النص الأصلي من Whisper</strong>
            <p>{draft.raw_text || "لم يُلتقط كلام واضح."}</p>
            {draft.decision === "CORRECTION_SUGGESTED" && <p>النص أدناه يتضمّن تصحيحًا مقترحًا. تحقّق منه.</p>}
          </div>}
          <label className="field mt">
            {draft ? "النص بعد المراجعة" : "أَو اُكْتُب السُّؤال"}
            <textarea className="large-input" value={question} maxLength={500}
              onChange={event => setQuestion(event.target.value)} placeholder="اكتب سؤالًا واضحًا واحدًا…" />
          </label>
          {needsEdit && <p role="alert">صحّح الجزء غير الواضح أو أعد التسجيل.</p>}
          <div className="row wrap">
            <Button className="grow" icon="Check" disabled={!question.trim() || needsEdit || question.length > 500}
              onClick={() => submit()}>أؤكّد السؤال وأطلب الخيارات</Button>
            {question.trim() && <AudioButton text={question} />}
          </div>
          {draft && <Button kind="secondary" className="full mt" onClick={abandon}>تجاهل التسجيل والبدء من جديد</Button>}
          <p className="sub small"><Icon name="ShieldCheck" size={17} /> للعرض ببيانات اصطناعية فقط. قد يُرسل السؤال المؤهل إلى خدمة خارجية.</p>
        </Panel>
        <Panel>
          {draft ? <>
            <h3>قبل التأكيد</h3>
            <p>تحقّق من النفي والأسماء ومن يقوم بالفعل. أكّد النص خلال خمس دقائق من التفريغ.</p>
          </> : <>
            <h3>أَمْثِلَة جاهِزَة</h3>
            <p className="sub">اختر سؤالًا لتعديله قبل تأكيده.</p>
            <div className="sample-list">
              {examples.map(q => <button key={q} onClick={() => setQuestion(q)}>{q}<Icon name="MessageCircle" size={17} /></button>)}
            </div>
            <p className="sub small">قد يطلب النظام توضيحًا. السؤال الثالث قد يستخدم GPT بعد التأكيد ويحتاج موافقة المراجع.</p>
          </>}
        </Panel>
      </div>
    </> : busy[phase] ? (
      <Panel className="center-state processing" aria-live="polite">
        <ShamsMascot mood="think" className="center-bird" />
        <h2>{busy[phase]}</h2>
        <div className="loader"><i /><i /><i /></div>
        <Button kind="secondary" onClick={abandon}>إيقاف الانتظار والبدء من جديد</Button>
        <p className="sub small">إيقاف الانتظار لا يلغي طلبًا وصل إلى الخادم.</p>
      </Panel>
    ) : (
      <Panel className="center-state">
        <ShamsMascot mood="clarify" className="center-bird" />
        <h2 role="alert">{messages[phase]}</h2>
        {pending && <Button onClick={() => submit(pending)}>استئناف متابعة المراجعة</Button>}
        {!pending && !draft && question && <Button onClick={() => setPhase("compose")}>تعديل السؤال</Button>}
        <Button kind="secondary" onClick={abandon}>سؤال جديد</Button>
      </Panel>
    )}
    {showRecorder && <VoiceRecorder onAudio={receiveAudio} onClose={() => setShowRecorder(false)} />}
  </>;
}
