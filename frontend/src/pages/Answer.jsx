import { useChoiceLimit } from "../context/useChoiceLimit.js";
import { answers } from "../data/guidance.js";
import * as React from "react";
import { Navigate, useNavigate, useLocation } from "react-router";
import { useCommunication } from "../context/useCommunication.js";
import { useArabicPresentation } from "../context/useArabicPresentation.js";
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
import { needsById } from "../data/communication.js";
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
    session?.patientId === patient.id &&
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
          title="مَا فِي سُؤَال جْدِيد هَلَّق."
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
  const [requestedPage, setPage] = React.useState(restored?.restoreDetails?.page ?? 0);
  const isFallback = ({ id }) => id === "none" || id === "clarify";
  const fallbacks = [needsById.none, needsById.clarify].map(
    (fallback) =>
      session.options.find(({ id }) => id === fallback.id) ?? fallback,
  );
  const ordinaryOptions = session.options.filter(
    (option) => !isFallback(option),
  );
  const bothOption = session.both && {
    id: "__both",
    label: "الثِّنَيْن مَع بَعْضْ",
    request: ordinaryOptions
      .map(({ request, label }) => request || label)
      .join("، و"),
    icon: "Plus",
    combinedItems: ordinaryOptions,
  };
  const choices = bothOption
    ? [...ordinaryOptions, bothOption]
    : ordinaryOptions;
  const present = useArabicPresentation([
    session.question,
    ...[...choices, ...fallbacks].flatMap(({ label, request }) => [
      label,
      request,
    ]),
  ]);
  const question = present(session.question);
  const pageSize = useChoiceLimit(prefs);
  const pageCount = Math.ceil(choices.length / pageSize);
  const page = Math.min(requestedPage, Math.max(0, pageCount - 1));
  const pageOptions = choices.slice(page * pageSize, (page + 1) * pageSize);
  const scanOptions = [...choices, ...fallbacks];
  const hasBoth = (items) =>
    ordinaryOptions.every((option) => items.some(({ id }) => id === option.id));
  const isSelected = (option) =>
    option.id === "__both"
      ? hasBoth(selected)
      : selected.some(({ id }) => id === option.id);

  function toggleOption(option) {
    setSelectionRevision((revision) => revision + 1);
    setSelected((current) => {
      if (option.id === "__both")
        return hasBoth(current) ? [] : ordinaryOptions;
      if (current.some(({ id }) => id === option.id)) {
        return current.filter(({ id }) => id !== option.id);
      }
      if (!session.multi || isFallback(option)) return [option];
      return [...current.filter((item) => !isFallback(item)), option];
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
  const needsClarification = selected.some((H) => H.id === "clarify");
  return (
    <>
      <ProgressIndicator current={1} total={2} label="جَوابَك عَلى السُّؤال" />
      <div className="question-banner">
        <div>
          <span>
            <Icon name="MessageCircle" size={18} />
            {" السُّؤال المُوَجَّه لَك"}
          </span>
          <h1>{question.displayText}</h1>
          {session.source === "demo" && (
            <small className="question-demo-label">{"خِيارات تَجْرِيبِيَّة"}</small>
          )}
        </div>
        <AudioButton text={question.originalText} spoken={question} />
      </div>
      <GuidanceBubble
        mood={
          needsClarification ? "reassure" : selected.length ? "help" : "listen"
        }
        revision={selectionRevision}
        text={
          needsClarification
            ? answers.clarify
            : selected.length
              ? answers.confirm
              : answers.choose
        }
        sub={
          session.multi
            ? answers.multiple
            : answers.single
        }
      />
      {prefs.single ? (
        <SingleSwitchScanner
          present={present}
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
            ...scanOptions,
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
                present={present}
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
                {page + 1} مِن {pageCount}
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
          <div className="special-options">
            {fallbacks.map((H) => (
              <ChoiceCard
                item={H}
                present={present}
                selected={selected.some((ue) => ue.id === H.id)}
                onSelect={() => toggleOption(H)}
                key={H.id}
              />
            ))}
          </div>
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
          {"سُؤال جَدِيد"}
        </button>
      </div>
      <MessageComposer
        items={selected}
        present={present}
        remove={toggleOption}
        action={reviewAnswer}
        label="راجِع جَوابِي"
      />
    </>
  );
}
export { Answer };
