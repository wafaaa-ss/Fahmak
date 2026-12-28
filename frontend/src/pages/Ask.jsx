import * as React from "react";
import { useLocation, useNavigate } from "react-router";
import { useCommunication } from "../context/useCommunication.js";
import { guidance } from "../data/guidance.js";
import { transcribe, reviewTranscript, clarifiedDraft, generate, checkReview, authorizedSession } from "../services/questionService.js";
import { backendHealth } from "../services/communicationService.js";
import { toWav } from "../services/audio.js";
import { PageHeading, Panel } from "../components/common/Feedback.jsx";
import {
  GuidanceBubble,
  ShamsMascot,
} from "../components/common/ShamsMascot.jsx";
import { Button, AudioButton } from "../components/common/Buttons.jsx";
import { Icon } from "../components/ui/Icon.jsx";
import { SingleSwitchScanner } from "../components/accessibility/SingleSwitchScanner.jsx";
import { VoiceRecorder } from "../components/communication/VoiceRecorder.jsx";
import { exampleQuestions } from "../data/communication.js";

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
  const [health, setHealth] = React.useState(null);
  React.useEffect(() => {
    const controller = new AbortController();
    const refresh = async () => {
      try {
        const status = await backendHealth(controller.signal);
        if (!controller.signal.aborted) setHealth(status);
      } catch {
        if (!controller.signal.aborted) setHealth(null);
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
    {!health ? "حالة الخادم غير متاحة" : health.mode !== "classifier"
      ? "الخادم في وضع تجريبي"
      : health.dynamic_generation === "disabled"
        ? "توليد الخيارات غير مفعّل"
        : <>طلبات التوليد المتبقية على الخادم: <strong>{health.azure_requests_remaining}</strong></>}
    {" · "}الردود الجاهزة لا تستهلك طلبات.
  </p>;
}

// The API also returns clarification_required when it cannot authorize answers.
const clarificationReasons = new Set([
  "invalid_input", "invalid_question", "asr_uncertain", "ambiguous_fragment",
  "multiple_questions", "multiple_topic_cues", "verifier_compound", "verifier_ambiguous",
  "transcript_review_required", "confirm_or_correct_transcript",
]);

function TranscriptChange({ before, after }) {
  if (!before || before === after) return null;
  const left = before.trim().split(/\s+/u);
  const right = after.trim().split(/\s+/u);
  let start = 0, end = 0;
  const n = Math.min(left.length, right.length);
  while (start < n && left[start] === right[start]) start++;
  while (start + end < n && left.at(-1-end) === right.at(-1-end)) end++;
  if (start === n && left.length === right.length) return null;
  const line = words => words.map((word, i) =>
    i < start || i >= words.length - end ? word + " " : <strong key={i}>{word} </strong>);
  return <div role="status">
    <p>النص أثناء التسجيل: {line(left)}</p>
    <p>النص النهائي المقترح: {line(right)}</p>
  </div>;
}

function NoOptions({ question, reason, onNew }) {
  const { prefs } = useCommunication();
  const navigate = useNavigate();
  const actions = [
    { id: "home", label: "الرَّئِيسِيَّة", icon: "House", select: () => navigate("/patient/home") },
    { id: "new", label: "سُؤال آخَرْ", icon: "Plus", select: onNew },
  ];
  return <Panel className="center-state">
    <ShamsMascot mood="clarify" className="center-bird" />
    <div role="status">
      <h2>ما فِي خِيارات مُتاحَة حَالِيًّا</h2>
      <p>{({
        outside_scope: "السؤال خارج نطاق الخيارات المدعومة.",
        verifier_disagreement: "اختلف تحديد معنى السؤال، فلم تُعرض إجابات.",
        verifier_ambiguous: "تعذّر التحقق من معنى السؤال بهذه الصياغة.",
        generation_disabled: "توليد الإجابات أو المراجعة غير متاح حاليًا.",
        budget_exhausted: "نفد رصيد التوليد المحلي.",
        rate_limited: "وصلت خدمة التوليد لحد الطلبات المؤقت. حاول لاحقًا.",
        review_rejected: "لم يعتمد المراجع الخيارات.",
        review_expired: "انتهت المراجعة أو لم تعد متاحة في هذه الجلسة.",
        unavailable: "تعذّر الاتصال بخدمة تجهيز الإجابات.",
      })[reason] || "لم تصل خيارات معتمدة للعرض."}</p>
      <p className="sub" dir="auto">{question}</p>
    </div>
    {prefs.single ? (
      <SingleSwitchScanner items={actions} onSelect={action => action.select()} />
    ) : (
      <div className="row wrap">
        {actions.map(action => <Button key={action.id} icon={action.icon} aria-label={action.label}
          kind={action.id === "home" ? "secondary" : "primary"} onClick={action.select}>
          {action.id === "new" && action.label}
        </Button>)}
      </div>
    )}
  </Panel>;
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
  React.useEffect(() => () => request.current?.abort(), []);

  function abandon() {
    setShowRecorder(false);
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
        setShowRecorder(false);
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

  function receiveAudio(file, recorded = false, visible = "", preview = visible) {
    run(async signal => {
      setPhase("transcribing");
      const wav = recorded ? file : await toWav(file, false);
      signal.throwIfAborted();
      const result = await transcribe(wav, signal);
      signal.throwIfAborted();
      setDraft({ ...result, preview });
      setRevision(null);
      setQuestion(result.text);
      if (visible.trim() && visible.length <= 500 && visible === result.raw_text &&
          visible === result.text && result.decision === "NO_KNOWN_CORRECTION") {
        await confirmVoice(result, visible, "confirm", signal);
        return;
      }
      setPhase("compose");
    });
  }

  function reviewAudio(action) {
    run(signal => confirmVoice(draft, question, action, signal));
  }

  async function confirmVoice(source, text, action, signal) {
    setPhase("reviewing");
    const receipt = await reviewTranscript(source, text, action, signal);
    signal.throwIfAborted();
    setDraft(receipt);
    if (receipt.review_status === "correction_required") {
      setRevision(text);
      setPhase("compose");
      return;
    }
    setRevision(null);
    await sendQuestion(text, receipt, null, signal);
  }

  function edit(text) {
    setQuestion(text);
    if (draft?.reviewed_text != null)
      setDraft({ ...draft, reviewed_text: null, review_status: "unreviewed" });
  }

  function submit(resume = null) {
    const text = draft ? draft.reviewed_text : question;
    if (!text?.trim() || text !== question) return;
    run(signal => sendQuestion(text, draft, resume, signal));
  }

  function noOptions(cause) {
    // Keep the confirmed question for display, never reuse a consumed voice draft.
    setShowRecorder(false);
    setDraft(null);
    setRevision(null);
    setReason(cause);
    setError("");
    setPending(null);
    setPhase("noOptions");
  }

  async function sendQuestion(text, draft, resume, signal) {
    let result;
    let review = resume;
    if (!review) {
      setPhase("processing");
      try {
        result = await generate(text, draft, signal);
      } catch (error) {
        // Keep invalid requests and expired draft errors separate from generation failures.
        if (signal.aborted || error.status === 409 || error.status === 422) throw error;
        return noOptions(error.status === 429 ? "rate_limited" : "unavailable");
      }
      signal.throwIfAborted();
      if (result?.status === "review_required" && result.reason === "pending_human_review" && result.review_id) {
        review = { id: result.review_id, until: Date.now() + 600000 };
        setPending(review);
      }
    }
    if (review) {
      setShowRecorder(false);
      setPhase("waiting");
      while (true) {
        if (Date.now() >= review.until) {
          setPending(null);
          return noOptions("review_expired");
        }
        await pause(signal);
        try {
          result = await checkReview(review.id, signal);
        } catch (error) {
          if (!signal.aborted && error.status === 404) return noOptions("review_expired");
          throw error;
        }
        signal.throwIfAborted();
        if (result.status !== "review_required") break;
        if (result.reason !== "pending_human_review" || result.review_id !== review.id) throw new Error("تعذّر مطابقة المراجعة.");
      }
      setPending(null);
    }
    // ScopeVerifier also abstains on wording outside its answer grammar.
    // An eligibility refusal after exact voice review cannot invalidate that review.
    if (draft?.reviewed_text === text && result?.status === "clarification_required" &&
        result.reason === "verifier_ambiguous" && result.failure_stage === "eligibility" &&
        result.allow_response_options === false) {
      return noOptions(result?.reason);
    }
    if (result?.status === "clarification_required" && clarificationReasons.has(result.reason)) {
      setReason(result.reason);
      setOriginal(first => first || result.original_question || text);
      setRevision(text);
      if (draft) setDraft(clarifiedDraft(draft, result));
      setPhase(showRecorder && !review ? "compose" : "clarify");
      return;
    }
    if (result?.status !== "success") return noOptions(result?.reason);
    let authorized;
    try {
      authorized = authorizedSession(result, text, Boolean(review));
    } catch {
      return noOptions(result?.reason);
    }
    const session = createSession({ ...authorized, originalText: original || text });
    navigate("/patient/question", { replace: Boolean(previous), state: { sessionId: session.id } });
  }

  const reviewed = Boolean(draft && draft.reviewed_text === question);
  React.useEffect(() => {
    if (phase === "compose" && (draft || original)) editor.current?.focus();
  }, [phase, draft, original]);

  if (phase === "noOptions") return <NoOptions reason={reason} question={question} onNew={() => {
    abandon();
    navigate("/patient/ask", { replace: true, state: null });
  }} />;

  const busy = {
    reviewing: "جارٍ تسجيل قرارك بشأن النص…",
    transcribing: "جارٍ تجهيز النص…",
    processing: "جارٍ التحقّق من السؤال والخيارات المتاحة…",
    waiting: "بانتظار مراجعة بشرية. ستظهر الخيارات هنا بعد الموافقة فقط.",
  };
  const messages = {
    clarify: ({
      verifier_ambiguous: "لم نتمكّن من التحقق من هذه الصياغة. وضّح المقصود بسؤال واحد.",
      multiple_questions: "اسأل سؤالًا واحدًا في كل مرة.",
      multiple_topic_cues: "افصل المواضيع واسأل عن كل موضوع لوحده.",
    })[reason] || "السؤال غير واضح. حدّد المقصود وأعد المحاولة.",
    error,
  };
  const needsEdit = (revision !== null && question.trim() === revision.trim()) ||
    (draft?.decision === "CLARIFY" && question.trim() === draft.raw_text.trim());
  const invalid = !question.trim() || needsEdit || question.length > 500;

  return <>
    <PageHeading title="وَجِّه سُؤالًا لِلْمَرِيض"
      sub="لِلطّاقِم أَو المُرافِق: سَجِّل سُؤالًا أَو اُكْتُبُه، وَالمَرِيض بِجاوِب مِن الخِيارات." back="/patient/home" />
    {phase === "waiting" && <div className="row wrap">
      <RequestBudget phase={phase} />
      <a className="btn secondary" href="#/staff/reviews" target="_blank" rel="noopener noreferrer">
        فتح شاشة المراجع المخوّل
      </a>
      <span className="sub small">للمراجعة، افتح الرابط في نافذة خاصة منفصلة عن جلسة المريض.</span>
    </div>}
    {showRecorder ? null : phase === "compose" ? <>
      <GuidanceBubble mood="listen" text={draft ? "هيك كان سؤالك؟" : guidance.ask.text}
        sub={draft ? "اقرأ النص. إذا كان صحيحًا أكّده كما هو، أو صحّحه أولًا." : guidance.ask.sub} />
      <div className="ask-grid">
        <Panel>
          {!draft && (
            <Button className="full record-primary" icon="Mic"
              onClick={() => { stopAudio(); setShowRecorder(true); }}>سَجِّل سُؤالًا بِصَوْتِك</Button>
          )}
          {original && <div className="transcript-original">
            <strong>السؤال الأصلي قبل التوضيح</strong><p>{original}</p>
          </div>}
          {draft && <div className="transcript-original">
            <strong>النص الأصلي</strong>
            <p>{draft.raw_text || "لم يُلتقط كلام واضح."}</p>
            {draft.decision === "CORRECTION_SUGGESTED" && <p>النص أدناه يتضمّن تصحيحًا مقترحًا. تحقّق منه.</p>}
          </div>}
          <label className="field mt">
            {draft ? "النص بعد المراجعة" : "أَو اُكْتُب السُّؤال"}
            <textarea ref={editor} className="large-input" value={question} maxLength={500}
              onChange={event => edit(event.target.value)} placeholder="مِثال: شُو اللِّي مُضايِقَك هَسَّا؟"
              aria-label={draft ? "النص بعد المراجعة" : "السُّؤال لِلْمَرِيض"} />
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
          <div className="row wrap">
            {(!draft || reviewed) && <Button className="grow" icon={draft ? "Check" : "Sparkles"} disabled={invalid}
              onClick={() => submit()}>{draft ? "أرسل النص المُراجَع وأطلب الخيارات" : "اِعْرِض خِيارات الإِجابَة"}</Button>}
            {question.trim() && <AudioButton text={question} />}
          </div>
          {draft && <Button kind="secondary" className="full mt" onClick={abandon}>تجاهل التسجيل والبدء من جديد</Button>}
          <p className="sub small"><Icon name="ShieldCheck" size={17} /> بيانات اصطناعية فقط. قد يُرسَل السؤال خارجيًا.</p>
        </Panel>
        <Panel>
          {draft ? <>
            <h3>قبل التأكيد</h3>
            <p>تحقّق من النفي والأسماء ومن يقوم بالفعل. أكّد النص خلال خمس دقائق من التفريغ.</p>
          </> : <>
            <h3>أَمْثِلَة جاهِزَة</h3>
            <p className="sub">اِخْتَر سُؤالًا لِمُراجَعَتِه قَبْل الإِرْسال.</p>
            <div className="sample-list">
              {exampleQuestions.map(q => <button key={q} onClick={() => { edit(q); editor.current?.focus(); }}>{q}<Icon name="MessageCircle" size={17} /></button>)}
            </div>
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
    {showRecorder && <VoiceRecorder onAudio={receiveAudio} status={busy[phase]}
      onClose={() => phase === "compose" && !draft ? setShowRecorder(false) : abandon()}>
      {phase === "compose" && draft && <>
        <p role="status">{needsEdit ? "وضّح السؤال بكلمات أخرى قبل الإرسال." :
          draft.decision === "CORRECTION_SUGGESTED" ? "تحقّق من التصحيح المقترح." : "راجع النص النهائي قبل إرساله."}</p>
        <TranscriptChange before={draft.preview} after={draft.text} />
        {draft.raw_text !== question && <p>النص الأصلي: {draft.raw_text}</p>}
        <textarea ref={editor} className="large-input" value={question} maxLength={500}
          aria-label="نص السؤال" onChange={event => edit(event.target.value)} />
        <div className="row wrap">
          <Button icon="Check" disabled={invalid} onClick={() => reviewAudio("confirm")}>تأكيد وإرسال السؤال</Button>
          <Button kind="secondary" onClick={() => reviewAudio("uncertain")}>مش متأكّد</Button>
          <Button kind="danger" onClick={() => reviewAudio("reject")}>أرفض النص</Button>
        </div>
      </>}
    </VoiceRecorder>}
  </>;
}
