import { nowIso } from "../data/communication.js";

// Confirmed communication stays in memory for this tab's session.
const records = new Map();
export const localHistory = {
  list: () => [...records.values()].reverse(),
  async confirm(message) {
    if (!records.has(message.id)) {
      records.set(message.id, {
        ...message,
        status: "confirmed",
        createdAt: nowIso(),
      });
    }
    return records.get(message.id);
  },
};

const configured = import.meta.env?.VITE_API_BASE_URL?.trim();
const loopback = ["localhost", "127.0.0.1", "[::1]"];
const host = globalThis.location;
const development = import.meta.env?.DEV && host && loopback.includes(host.hostname);
const base = (configured || (development
  ? host.protocol + "//" + host.hostname + ":8001/api/v1"
  : "/api/v1")).replace(/\/$/, "");

export function backendHealth(signal) {
  return requestJson("/health", { signal }, 5000);
}

export async function requestJson(path, options = {}, timeout = 90000) {
  const api = base === "/api/v1" ? null : new URL(base, host?.origin);
  if (api && (api.username || api.password || api.search || api.hash ||
      !(api.protocol === "https:" || (loopback.includes(api.hostname) && api.protocol === "http:"))))
    throw new Error("عنوان الخادم غير آمن.");
  const controller = new AbortController();
  const abort = () => controller.abort();
  options.signal?.throwIfAborted();
  options.signal?.addEventListener("abort", abort, { once: true });
  const timer = setTimeout(abort, timeout);
  try {
    const url = path === "/health" ? (api ? new URL(path, api) : path) : base + path;
    const response = await fetch(url, {
      ...options, signal: controller.signal, credentials: "include",
      cache: "no-store", redirect: "error", referrerPolicy: "no-referrer",
    });
    if (!response.ok) {
      const detail = response.status === 503 ? await response.json().catch(() => null) : null;
      const failure = new Error(({
        403: "تحقّق من صلاحية المراجع واستخدم جلسة منفصلة عن المريض.",
        404: "انتهت المراجعة أو تغيّرت جلسة المتصفح.",
        409: "انتهت صلاحية المسودة أو استُخدمت. ابدأ من جديد.",
        413: "حجم التسجيل أكبر من المسموح.",
        422: "تعذّر قبول البيانات. تأكد من النص أو من وضوح التسجيل ومدته.",
        429: "بلغت الخدمة حدّ الطلبات المؤقت. احتُسبت المحاولة من الميزانية المحلية. لم نُعِد الإرسال تلقائيًا.",
        503: detail?.reason === "classifier_unavailable"
          ? "تعذّر تشغيل مصنّف الأسئلة. لم تُعتمد أي خيارات."
          : "إحدى خدمات المعالجة غير متاحة حاليًا.",
        504: "انتهت مهلة المعالجة. لم تُعتمد إجابة.",
      })[response.status] || "تعذّر إكمال الطلب.");
      failure.status = response.status;
      throw failure;
    }
    return await response.json();
  } catch (error) {
    if (controller.signal.aborted) throw new Error("انتهت مهلة الانتظار. تحقّق من حالة الخدمة.", { cause: error });
    if (error instanceof TypeError || error instanceof SyntaxError)
      throw new Error("تعذّر الاتصال بخادم فاهمك أو قراءة الرد.", { cause: error });
    throw error;
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", abort);
  }
}
