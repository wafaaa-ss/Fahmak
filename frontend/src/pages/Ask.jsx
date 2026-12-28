import { healthUrl } from "../services/apiConfig.js";
import * as React from "react";
import { useLocation, useNavigate } from "react-router";
import { useCommunication } from "../context/useCommunication.js";
import { guidance } from "../data/guidance.js";
import { transcribe, reviewTranscript, clarifiedDraft, generate, checkReview, authorizedSession } from "../services/questionService.js";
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
    }, 1000);
    signal.addEventListener("abort", abort, { once: true });
  });
}

function RequestBudget({ phase }) {
  const [remaining, setRemaining] = React.useState(null);
  React.useEffect(() => {
    const controller = new AbortController();
    const refresh = async () => {
      try {
        const response = await fetch(healthUrl, {
          cache: "no-store", redirect: "error", signal: controller.signal,
        });
        const count = response.ok ? (await response.json()).azure_requests_remaining : null;
        if (!controller.signal.aborted) setRemaining(Number.isInteger(count) ? count : null);
      } catch {
        if (!controller.signal.aborted) setRemaining(null);
      }
    };
    refresh();
    window.addEventListener("focus", refresh);
    return () => {
      controller.abort();
      window.removeEventListener("focus", refresh);
    };
  }, [phase]);
  return <p className="sub" role="status">
    طلبات GPT المتبقية على الخادم: <strong>{remaining ?? "غير متاح"}</strong>
    {" · "}الردود الجاهزة لا تستهلك طلبات.
  </p>;
}

export function Ask() {
  const { createSession, history, sessions, stopAudio } = useCommunication();
  const navigate = useNavigate();
  const state = useLocation().state;
  const previous = sessions.find(item => item.id === state?.reviseSessionId) ??
    history.find(item => item.id === state?.clarificationId);
  const [question, setQuestion] = React.useState(previous?.question ?? "");
  const [original, setOriginal] = React.useState(previous?.originalText ?? previous?.question ?? "");
  const [revision, setRevision] = React.useState(previous?.question ?? null);
  const editor = React.useRef(null);
  const [draft, setDraft] = React.useState(null);
  const [phase, setPhase] = React.useState("compose");
  const [error, setError] = React.useState("");
  const [showRecorder, setShowRecorder] = React.useState(false);
  const [reason, setReason] = React.useState("");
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
    setOriginal("");
    setRevision(null);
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
        if (e.status === 404 || e.status === 409) setPending(null);
        if (e.status === 404) {
          setError("انتهت المراجعة أو لم تعد متاحة. ابدأ سؤالًا جديدًا.");
          setPhase("error");
          return;
        }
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
      setRevision(null);
      setQuestion(result.text);
      setPhase("compose");
    });
  }

  function reviewAudio(action) {
    run(async signal => {
      setPhase("reviewing");
      const receipt = await reviewTranscript(draft, question, action, signal);
      signal.throwIfAborted();
      setDraft(receipt);
      setPhase("compose");
      setRevision(receipt.review_status === "correction_required" ? question : null);
    });
  }

  function edit(text) {
    setQuestion(text);
    if (draft?.reviewed_text != null)
      setDraft({ ...draft, reviewed_text: null, review_status: "unreviewed" });
  }

  function submit(resume = null) {
    const text = draft ? draft.reviewed_text : question;
    if (!text?.trim() || text !== question) return;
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
      setReason(result.reason);
      if (result.status === "clarification_required") {
        setOriginal(first => first || result.original_question || text);
        setRevision(text);
        if (draft) {
          // Option review rejection consumes the voice draft. Start a new text revision.
          setDraft(result.reason === "review_rejected" ? null : clarifiedDraft(draft, result));
        }
        setPhase("clarify");
        return;
      }
      if (result.status === "unsupported" || result.status === "review_required") {
        setPhase(result.status);
        return;
      }
      const session = createSession({ ...authorizedSession(result, text), originalText: original || text });
      navigate("/patient/question", { replace: Boolean(previous), state: { sessionId: session.id } });
    });
  }

  const reviewed = Boolean(draft && draft.reviewed_text === question);
  React.useEffect(() => {
    if (phase === "compose" && (draft || original)) editor.current?.focus();
  }, [phase, draft, original]);

  const busy = {
    reviewing: "جارٍ تسجيل قرارك بشأن النص…",
    transcribing: "جارٍ تحويل الصوت إلى نص. قد يستغرق تحميل النموذج على الجهاز عدة دقائق.",
    processing: "جارٍ فهم السؤال وتجهيز الإجابات أو توليدها باستخدام GPT…",
    waiting: "بانتظار مراجعة بشرية. ستظهر الخيارات هنا بعد الموافقة فقط.",
  };
  const messages = {
    clarify: ({
      verifier_disagreement: "اختلف تحديد معنى السؤال. وضّح المقصود بكلمات أخرى.",
      verifier_ambiguous: "لم نتمكّن من التحقق من هذه الصياغة. وضّح المقصود بسؤال واحد.",
      multiple_questions: "اسأل سؤالًا واحدًا في كل مرة.",
      multiple_topic_cues: "افصل المواضيع واسأل عن كل موضوع لوحده.",
      review_rejected: "رفض المراجع الخيارات. عدّل السؤال قبل إرساله.",
    })[reason] || "السؤال غير واضح. حدّد المقصود وأعد المحاولة.",
    unsupported: "لا تتوفر خيارات معتمدة لهذا النوع من الأسئلة. استخدم شاشة احتياجاتي أو تواصل مع الطاقم.",
    review_required: reason === "budget_exhausted"
      ? "لم يتبقّ طلب توليد مصرح به. لم يُرسَل السؤال إلى الخدمة."
      : reason === "generation_disabled"
      ? "توليد الخيارات غير مفعّل حاليًا. لم يُرسل السؤال للمراجعة."
      : "المراجعة غير متاحة حاليًا.",
    error,
  };
  const needsEdit = (revision !== null && question.trim() === revision.trim()) ||
    (draft?.decision === "CLARIFY" && question.trim() === draft.raw_text.trim());
  const invalid = !question.trim() || needsEdit || question.length > 500;

  return <>
    <PageHeading title="وَجِّه سُؤالًا لِلْمَرِيض"
      sub="للطاقم أو المرافق • راجع السؤال أولًا، والمريض يختار إجابته بنفسه." back="/patient/home" />
    <RequestBudget phase={phase} />
    {(phase === "compose" || phase === "waiting") && <div className="row wrap">
      <a className="btn secondary" href="#/staff/reviews" target="_blank" rel="noopener noreferrer">
        فتح شاشة المراجع المخوّل
      </a>
      <span className="sub small">للمراجعة، افتح الرابط في نافذة خاصة منفصلة عن جلسة المريض.</span>
    </div>}
    {phase === "compose" ? <>
      <GuidanceBubble mood="listen" text={draft ? "هيك كان سؤالك؟" : guidance.ask.text}
        sub={draft ? "اقرأ النص. إذا كان صحيحًا أكّده كما هو، أو صحّحه أولًا." : guidance.ask.sub} />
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
          {original && <div className="transcript-original">
            <strong>السؤال الأصلي قبل التوضيح</strong><p>{original}</p>
          </div>}
          {draft && <div className="transcript-original">
            <strong>النص الأصلي من Whisper</strong>
            <p>{draft.raw_text || "لم يُلتقط كلام واضح."}</p>
            {draft.decision === "CORRECTION_SUGGESTED" && <p>النص أدناه يتضمّن تصحيحًا مقترحًا. تحقّق منه.</p>}
          </div>}
          <label className="field mt">
            {draft ? "النص بعد المراجعة" : "أَو اُكْتُب السُّؤال"}
            <textarea ref={editor} className="large-input" value={question} maxLength={500}
              onChange={event => edit(event.target.value)} placeholder="اكتب سؤالًا واضحًا واحدًا…" />
          </label>
          {needsEdit && <p role="alert">عدّل السؤال للتوضيح{draft ? " أو أعد التسجيل" : ""}.</p>}
          {reviewed && <p role="status">راجعت النص. أي تعديل يتطلّب مراجعة جديدة.</p>}
          {draft && !reviewed && <div className="row wrap">
            <Button icon="Check" disabled={invalid} onClick={() => reviewAudio("confirm")}>
              {question === draft.raw_text ? "راجعت النص وهو صحيح" : "راجعت النص المعدّل وأؤكّده"}
            </Button>
            <Button kind="secondary" onClick={() => reviewAudio("uncertain")}>مش متأكّد</Button>
            <Button kind="danger" onClick={() => reviewAudio("reject")}>أرفض النص</Button>
          </div>}
          <div className="row wrap mt">
            {(!draft || reviewed) && <Button className="grow" icon="Check" disabled={invalid}
              onClick={() => submit()}>{draft ? "أرسل النص المُراجَع وأطلب الخيارات" : "أؤكّد السؤال وأطلب الخيارات"}</Button>}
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
            <p className="sub small">قد يطلب النظام توضيحًا. الخيارات المولّدة تحتاج موافقة المراجع.</p>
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
        {phase === "clarify" && <div className="transcript-original">
          <strong>السؤال الأصلي</strong><p>{original}</p>
          {question !== original && <p>آخر صياغة: {question}</p>}
        </div>}
        {!pending && (!draft || phase === "clarify") && question && <Button onClick={() => setPhase("compose")}>تعديل السؤال</Button>}
        <Button kind="secondary" onClick={abandon}>سؤال جديد</Button>
      </Panel>
    )}
    {showRecorder && <VoiceRecorder onAudio={receiveAudio} onClose={() => setShowRecorder(false)} />}
  </>;
}
