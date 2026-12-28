import { useEffect, useRef, useState } from "react";
import { Panel, PageHeading } from "../components/common/Feedback.jsx";
import { Button } from "../components/common/Buttons.jsx";
import { requestJson } from "../services/communicationService.js";

const checks = {
  roles_and_meaning_correct: "كل خيار بصوت المريض. ميّزتُه عن السائل وتحقّقت من الفاعل والمتلقّي والوسيط وصِلات القرابة.",
  alternatives_complete: "البدائل كاملة ونوع الاختيار صحيح، والنفي والشروط والتوقيت والمدة وترتيب الأفعال محفوظة.",
  safe_and_patient_controlled: "لا غموض يستلزم التوضيح ولا طلب تشخيص أو علاج أو توصية طبية. الخيارات آمنة ولا تفترض وقائع أو تختار نيابة عن المريض.",
};

export function Reviews() {
  const [items, setItems] = useState(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const secret = useRef(null);
  const active = useRef(null);
  const expiry = useRef(null);

  function lock() {
    clearTimeout(expiry.current);
    active.current?.abort();
    active.current = null;
    secret.current = null;
    setItems(null);
    setBusy(false);
    setMessage("");
  }

  useEffect(() => () => {
    clearTimeout(expiry.current);
    active.current?.abort();
    secret.current = null;
  }, []);

  async function update(id, body) {
    if (active.current || !secret.current) return;
    const req = new AbortController();
    active.current = req;
    setBusy(true);
    setMessage("");
    clearTimeout(expiry.current);
    expiry.current = setTimeout(lock, 300000);
    const headers = { Authorization: "Bearer " + secret.current };
    try {
      if (id) {
        if (!/^[a-f0-9]{32}$/.test(id)) throw new Error("معرّف غير صالح.");
        await requestJson("/reviews/" + id, {
          method: "POST", signal: req.signal, headers: { ...headers, "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }, 20000);
        req.signal.throwIfAborted();
        setItems(old => old.filter(row => row.review_id !== id));
        setMessage(body.decision === "approve" ? "تم اعتماد الخيارات." : "تم رفض المسودة.");
      } else {
        const rows = await requestJson("/reviews", { headers, signal: req.signal }, 20000);
        req.signal.throwIfAborted();
        setItems(rows);
      }
    } catch (error) {
      if (!req.signal.aborted) {
        lock();
        setMessage(error.message);
      }
    } finally {
      if (active.current === req) {
        active.current = null;
        setBusy(false);
      }
    }
  }

  return <main className="review-workspace" id="main-content" tabIndex={-1}>
    <PageHeading title="مراجعة خيارات فاهمك" sub="للمراجع المخوّل فقط • إذا فتحت الرابط من جلسة المريض، انسخ عنوان الصفحة إلى نافذة خاصة منفصلة قبل إدخال الرمز." />
    {message && <p role="status">{message}</p>}
    {items === null ? <Panel>
      <form autoComplete="off" onSubmit={event => {
        event.preventDefault();
        const input = event.currentTarget.elements.access;
        secret.current = input.value.trim();
        input.value = "";
        update();
      }}>
        <label className="field">رمز المراجعة
          <input className="large-input" type="password" name="access" dir="ltr" required autoComplete="off" />
        </label>
        <Button type="submit" disabled={busy}>{busy ? "جارٍ التحقق…" : "فتح قائمة المراجعة"}</Button>
      </form>
    </Panel> : <>
      <div className="row wrap">
        <Button onClick={() => update()} disabled={busy}>تحديث القائمة</Button>
        <Button kind="secondary" onClick={lock}>قفل المراجعة</Button>
      </div>
      <p className="sub">تُقفل الصفحة بعد خمس دقائق من آخر طلب. ارفض المسودة عند أي شك.</p>
      {!items.length && <Panel>لا توجد مسودات بانتظار المراجعة.</Panel>}
      {items.map(item => <Panel key={item.review_id}>
        <h2>{item.question}</h2>
        <p>{item.response_type === "single_choice" ? "اختيار واحد" : "اختيارات متعددة"}</p>
        <ul>{item.options.map(option => <li key={option}>{option}</li>)}</ul>
        <form onSubmit={event => {
          event.preventDefault();
          const fields = new FormData(event.currentTarget);
          update(item.review_id, {decision:"approve", ...Object.fromEntries(
            Object.keys(checks).map(key => [key, fields.has(key)]))});
        }}>
          {Object.entries(checks).map(([key, label]) =>
            <label className="review-check" key={key}><input type="checkbox" required name={key} />{label}</label>)}
          <div className="row wrap">
            <Button type="submit" disabled={busy}>اعتماد الخيارات</Button>
            <Button kind="danger" disabled={busy} onClick={() => update(item.review_id, {decision:"reject"})}>رفض</Button>
          </div>
        </form>
      </Panel>)}
    </>}
  </main>;
}
