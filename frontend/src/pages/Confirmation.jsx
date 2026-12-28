import { useState } from "react";
import {
  Navigate,
  useLocation,
  useNavigate,
  useNavigationType,
} from "react-router";
import { useCommunication } from "../context/useCommunication.js";
import { ProgressIndicator } from "../components/common/Feedback.jsx";
import { Button, AudioButton } from "../components/common/Buttons.jsx";
import { ShamsMascot } from "../components/common/ShamsMascot.jsx";
import { Icon } from "../components/ui/Icon.jsx";
import { Pictogram } from "../components/communication/ChoiceCard.jsx";
import { SingleSwitchScanner } from "../components/accessibility/SingleSwitchScanner.jsx";

const confirmationOptions = [
  {
    id: "confirm",
    label: "نَعَم، هاد قَصْدِي",
    icon: "Check",
    request: "نعم هذا قصدي",
  },
  {
    id: "change",
    label: "بدي أغيّر الجواب",
    icon: "RotateCcw",
    request: "بدي أغير الجواب",
  },
  {
    id: "cancel",
    label: "إِلْغاء",
    icon: "X",
    request: "إِلْغاء",
  },
];

function MessageSummary({ message, confirmed = false, children }) {
  const items = confirmed ? message.options : message.items;
  return (
    <div className={confirmed ? "confirmation confirmed" : "confirmation"}>
      <ProgressIndicator current={confirmed ? 3 : 2} total={3} label="رسالتك" />
      <div className="confirm-stage">
        <ShamsMascot
          mood={confirmed ? "celebrate" : "think"}
          className="confirm-bird"
        />
        {confirmed && (
          <span className="success-label">
            <Icon name="CheckCircle2" size={18} />
            {" تَمَّ تَأْكِيد الرِّسالَة"}
          </span>
        )}
        <h1>{confirmed ? "تَمام! رِسالْتَك جاهِزَة." : "هَيْك قَصْدَك؟"}</h1>
        <p>
          {confirmed
            ? "رِسالْتَك واضِحَة وَجاهِزَة لِلشَّخْص اللِّي مَعَك."
            : "ما رَح نْأَكِّد إِشِي بِدُون اخْتِيارَك."}
        </p>
        <div className="confirm-items">
          {items.map((item) => (
            <div className="confirm-item" key={item.id}>
              <Pictogram item={item} />
              <strong>{item.label}</strong>
            </div>
          ))}
        </div>
        <div className="message-preview">
          <div>{message.text}</div>
          <AudioButton text={message.text} compact={false} />
        </div>
        {message.urgent && (
          <div className="urgent-note">
            <Icon name="AlertTriangle" />
            <p>
              <strong>{"طلب مهم"}</strong>
              <br />
              {
                "اِعْرِض الرِّسالَة لِلشَّخْص المَوْجُود مَعَك. النُّسْخَة التَّجْرِيبِيَّة لا تُرْسِل تَنْبِيهات حَقِيقِيَّة."
              }
            </p>
          </div>
        )}
        {children}
      </div>
    </div>
  );
}

function ConfirmationPanel() {
  const { draft, submitDraft, setDraft, prefs } = useCommunication();
  const { state } = useLocation();
  const navigate = useNavigate();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(false);
  const [leaving, setLeaving] = useState(false);
  // HashRouter finishes navigation separately from the synchronous draft update.
  if (leaving) return null;
  if (!draft || draft.id !== state?.draftId) {
    return <Navigate to="/patient/home" replace />;
  }

  function returnToDraft(keepSelection) {
    if (saving) return;
    setLeaving(true);
    if (!keepSelection) setDraft(null);
    navigate(-1);
  }

  async function confirm() {
    if (saving) return;
    setSaving(true);
    const record = await submitDraft(draft);
    if (!record) {
      setSaving(false);
      setError(true);
      return;
    }
    setLeaving(true);
    setDraft((current) => (current?.id === draft.id ? null : current));
    if (
      record.kind === "question" &&
      record.options.some(({ id }) => id === "clarify")
    ) {
      navigate("/patient/ask", {
        replace: true,
        state: { clarificationId: record.id },
      });
    } else {
      navigate("/patient/confirmed", {
        replace: true,
        state: { receiptId: record.id },
      });
    }
  }

  return (
    <MessageSummary message={draft}>
      {error && (
        <p className="error-box">{"ما تَمَّ تَأْكِيد الرِّسالَة. حاول مرة تانية."}</p>
      )}
      {prefs.single ? (
        <SingleSwitchScanner
          items={confirmationOptions}
          onSelect={({ id }) =>
            id === "confirm" ? confirm() : returnToDraft(id === "change")
          }
        />
      ) : (
        <div className="confirm-actions">
          <Button
            icon="Check"
            disabled={saving}
            className="full"
            onClick={confirm}
          >
            {saving ? "جاري التأكيد…" : "نَعَم، هاد قَصْدِي"}
          </Button>
          <Button
            kind="secondary"
            icon="RotateCcw"
            className="full"
            onClick={() => returnToDraft(true)}
          >
            {"لَأ، بِدِّي أَغَيِّر الجَواب"}
          </Button>
          <button className="text-btn" onClick={() => returnToDraft(false)}>
            {"إِلْغاء"}
          </button>
        </div>
      )}
    </MessageSummary>
  );
}

function ConfirmationReceipt() {
  const { history } = useCommunication();
  const { state } = useLocation();
  const navigation = useNavigationType();
  const navigate = useNavigate();
  // Show the receipt only on completion, never on a history traversal.
  const record =
    navigation === "REPLACE" &&
    history.find(({ id }) => id === state?.receiptId);
  if (!record) return <Navigate to="/patient/home" replace />;

  return (
    <MessageSummary message={record} confirmed>
      <div className="confirm-actions">
        <button
          type="button"
          className="btn primary full"
          aria-label="الرَّئِيسِيَّة"
          onClick={() => navigate("/patient/home", { replace: true })}
        >
          <Icon name="House" size={34} />
        </button>
        <Button
          kind="secondary"
          className="full"
          icon="Mic"
          onClick={() => navigate("/patient/ask", { replace: true })}
        >
          {"وَجِّه سُؤالًا جَدِيدًا"}
        </Button>
      </div>
    </MessageSummary>
  );
}

export { ConfirmationPanel, ConfirmationReceipt };
