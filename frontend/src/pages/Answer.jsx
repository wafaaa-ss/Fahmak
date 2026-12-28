import * as React from "react";
import { Navigate, useNavigate, useLocation } from "react-router";
import { useCommunication } from "../context/useCommunication.js";
import { useMessageReview } from "../context/useMessageReview.js";
import {
  ShamsMascot,
  GuidanceBubble,
} from "../components/common/ShamsMascot.jsx";
import {
  EmptyState,
  ProgressIndicator,
} from "../components/common/Feedback.jsx";
import { Button, AudioButton } from "../components/common/Buttons.jsx";

import { Icon } from "../components/ui/Icon.jsx";
import { SingleSwitchScanner } from "../components/accessibility/SingleSwitchScanner.jsx";
import { ChoiceCard } from "../components/communication/ChoiceCard.jsx";
import { MessageComposer } from "../components/communication/MessageComposer.jsx";
function Answer() {
  const { active, sessions, patient } = useCommunication(),
    navigate = useNavigate(),
    location = useLocation(),
    sessionId = location.state?.sessionId;
  const isPending = (session) =>
    session?.authorized === true && session.patientId === patient.id &&
    ["awaiting", "selected"].includes(session.status);
  const session = sessionId
    ? sessions.find(
        (candidate) => candidate.id === sessionId && isPending(candidate),
      )
    : isPending(active)
      ? active
      : sessions.find(isPending);
  if (sessionId && !session) return <Navigate to="/patient/home" replace />;
  if (!session)
    return (
      <div className="center-state">
        <ShamsMascot mood="wait" className="center-bird" />
        <EmptyState
          icon="MessageCircle"
          title="ما في سؤال جديد هلّق."
          sub="فِيك تَبْدَأ سُؤالًا جَدِيدًا مِن نَفْس الجِهاز."
        >
          <Button onClick={() => navigate("/patient/ask")} icon="Mic">
            {"سُؤال لِلْمَرِيض"}
          </Button>
        </EmptyState>
      </div>
    );
  return <AnswerChoices key={session.id + location.key} session={session} />;
}
function AnswerChoices({ session }) {
  const { openReview, restoredDraft } = useMessageReview();
  const { prefs, setDraft, updateSession, setActiveId } = useCommunication();
  const navigate = useNavigate();
  const restored =
    restoredDraft?.sessionId === session.id ? restoredDraft : null;
  const [selected, setSelected] = React.useState(restored?.items ?? []);
  const [selectionRevision, setSelectionRevision] = React.useState(0);
  const [page, setPage] = React.useState(restored?.restoreDetails?.page ?? 0);
  const choices = session.options;
  const pageSize = prefs.large ? Math.min(prefs.count, 4) : prefs.count;
  const pageCount = Math.ceil(choices.length / pageSize);
  const pageOptions = choices.slice(page * pageSize, (page + 1) * pageSize);
  const isSelected = (option) => selected.some(({ id }) => id === option.id);

  function toggleOption(option) {
    setSelectionRevision((revision) => revision + 1);
    setSelected((current) => {
      if (current.some(({ id }) => id === option.id)) {
        return current.filter(({ id }) => id !== option.id);
      }
      if (!session.multi) return [option];
      return [...current, option];
    });
  }
  function reviewAnswer() {
    if (!selected.length) return;
    openReview({
      type: "question",
      items: selected,
      text: selected.map(({ request, label }) => request || label).join("، و"),
      sessionId: session.id,
      urgent: selected.some(({ urgent }) => urgent),
      restoreDetails: { page },
    });
  }
  return (
    <>
      <ProgressIndicator current={1} total={2} label="جَوابَك عَلى السُّؤال" />
      <div className="question-banner">
        <div>
          <span>
            <Icon name="MessageCircle" size={18} />
            {" السُّؤال المُوَجَّه لَك"}
          </span>
          <h1>{session.question}</h1>
          {session.source === "demo" && (
            <small className="question-demo-label">{"خِيارات تَجْرِيبِيَّة"}</small>
          )}
        </div>
        <AudioButton text={session.question} />
      </div>
      <GuidanceBubble
        mood={selected.length ? "help" : "listen"}
        revision={selectionRevision}
        text={selected.length
              ? "هاد اللِّي بِدَّك تِحْكِيه؟"
              : "اِخْتار اللِّي بِناسِبَك."
        }
        sub={
          session.multi
            ? "مُمْكِن تِخْتار أَكْثَر مِن جَواب."
            : "اِخْتار جَواب واحِد، أَو اُطْلُب تَوْضِيح."
        }
      />
      {prefs.single ? (
        <SingleSwitchScanner
          items={[
            ...(selected.length
              ? [
                  {
                    id: "__review",
                    label: "راجِع جَوابِي",
                    icon: "Check",
                  },
                ]
              : []),
            ...choices,
            {
              id: "__home",
              label: "الرَّئِيسِيَّة",
              icon: "House",
            },
          ]}
          onSelect={(H) =>
            H.id === "__review"
              ? reviewAnswer()
              : H.id === "__home"
                ? navigate("/patient/home")
                : toggleOption(H)
          }
        />
      ) : (
        <>
          <div className="choice-grid answer-grid">
            {pageOptions.map((H) => (
              <ChoiceCard
                item={H}
                selected={isSelected(H)}
                onSelect={() => toggleOption(H)}
                key={H.id}
              />
            ))}
          </div>
          {pageCount > 1 && (
            <div className="pagination">
              <Button
                icon="ChevronRight"
                kind="secondary"
                disabled={page === 0}
                onClick={() => setPage(page - 1)}
              >
                السّابِق
              </Button>
              <span aria-live="polite">
                {page + 1} من {pageCount}
              </span>
              <Button
                icon="ChevronLeft"
                kind="secondary"
                disabled={page + 1 >= pageCount}
                onClick={() => setPage(page + 1)}
              >
                التّالِي
              </Button>
            </div>
          )}

        </>
      )}
      <div className="row wrap question-controls">
        <button
          className="text-btn"
          onClick={() => {
            updateSession(session.id, { status: "cancelled" });
            setActiveId(null);
            setDraft((draft) =>
              draft?.sessionId === session.id ? null : draft,
            );
            navigate("/patient/ask", { replace: true });
          }}
        >
          {"لا أريد الإجابة / اطلب توضيحًا"}
        </button>
      </div>
      <MessageComposer
        items={selected}
        remove={toggleOption}
        action={reviewAnswer}
        label="راجِع جَوابِي"
      />
    </>
  );
}
export { Answer };
