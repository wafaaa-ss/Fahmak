import { guidance } from "../data/guidance.js";
import * as React from "react";
import { useNavigate, Link } from "react-router";
import { useCommunication } from "../context/useCommunication.js";
import { useArabicPresentation } from "../context/useArabicPresentation.js";
import { useMessageReview } from "../context/useMessageReview.js";
import {
  describePreferences,
  needs,
  needsById,
} from "../data/communication.js";
import { Icon } from "../components/ui/Icon.jsx";
import { ShamsMascot } from "../components/common/ShamsMascot.jsx";
import { AudioButton } from "../components/common/Buttons.jsx";
import { SingleSwitchScanner } from "../components/accessibility/SingleSwitchScanner.jsx";
import { ChoiceCard } from "../components/communication/ChoiceCard.jsx";
import { AboutShams } from "../layouts/PatientLayout.jsx";

function Home() {
  const { openReview } = useMessageReview();
  const { patient, prefs, sessions, setActiveId } = useCommunication(),
    v = useNavigate(),
    p = sessions.filter(
      (y) =>
        y.patientId === patient.id &&
        ["awaiting", "selected"].includes(y.status),
    ),
    [x, S] = React.useState(null),
    E = (y) => {
      openReview({
        type: "request",
        items: [y],
        text: y.request,
        urgent: y.urgent,
      });
    };
  const present = useArabicPresentation([p[0]?.question]);
  function openQuestion() {
    if (!p.length) {
      v("/patient/ask");
      return;
    }
    const sessionId = p[0].id;
    setActiveId(sessionId);
    v("/patient/question", { state: { sessionId } });
  }
  const prompt = x ? guidance.resume : guidance.home;
  return (
    <>
      <div className="patient-greeting">
        <div>
          <div className="sub">
            {"أَهْلًا وَسَهْلًا فِيك"}
          </div>
          <h1>{"شُو بِدَّك تِحْكِي اليَوْم؟"}</h1>
        </div>
        <span className="mode-pill">
          <Icon name="Accessibility" size={21} />
          {describePreferences(prefs)}
        </span>
      </div>
      <div className="patient-hero">
        <div className="patient-hero-art">
          <ShamsMascot
            mood={x ? "help" : "welcome"}
            revision={x || 0}
            className="home-bird"
          />
          <div className="hero-blob" />
        </div>
        <div className="patient-hero-copy">
          <h2>{prompt.text}</h2>
          <p>{prompt.sub}</p>
          <AudioButton
            text={prompt.text + " " + prompt.sub}
            compact={!1}
          />
        </div>
      </div>
      {p.length > 0 && (
        <button className="pending-banner" onClick={openQuestion}>
          <div className="pending-icon">
            <Icon name="MessageCircle" size={31} />
          </div>
          <div>
            <b>{"عِنْدَك سُؤال بِانْتِظارَك"}</b>
            <p>{present(p[0].question).displayText}</p>
          </div>
          <Icon name="ChevronLeft" />
        </button>
      )}
      {prefs.single ? (
        <SingleSwitchScanner
          items={[
            {
              id: "__needs",
              label: "بِدِّي أَطْلُب إِشِي",
              icon: "LayoutGrid",
            },
            {
              id: "__question",
              label: "سُؤال لِلْمَرِيض",
              icon: "MessageCircle",
            },
            {
              id: "__pain",
              label: "فِي إِشِي بِيوْجَعْنِي",
              icon: "HeartPulse",
            },
            { ...needsById.nurse, label: "بِدِّي المُمَرِّض" },
            ...needs.slice(0, 6).filter(({ id }) => id !== "nurse"),
          ]}
          onSelect={(y) =>
            y.id === "__needs"
              ? v("/patient/needs")
              : y.id === "__pain"
                ? v("/patient/pain")
                : y.id === "__question"
                  ? openQuestion()
                  : E(y)
          }
        />
      ) : (
        <>
          <div className="home-actions">
            <HomeAction
              icon="LayoutGrid"
              title="بِدِّي أَطْلُب إِشِي"
              sub="اِخْتار احْتِياجاتَك بِالصُّوَر"
              onClick={() => v("/patient/needs")}
              color="mint"
            />
            <HomeAction
              icon="Mic"
              title="سُؤال لِلْمَرِيض"
              sub={
                p.length ? "فِي سُؤال بِانْتِظارَك" : "لِلطّاقِم وَالمُرافِق: اِسْأَل المَرِيض"
              }
              onClick={openQuestion}
              color="blue"
            />
            <HomeAction
              icon="HeartPulse"
              title="فِي إِشِي بِيوْجَعْنِي"
              sub="حَدِّد مَكان الوَجَع"
              onClick={() => v("/patient/pain")}
              color="coral"
            />
            <HomeAction
              icon="Stethoscope"
              title="بِدِّي المُمَرِّض"
              sub="طَلَب مُساعَدَة مِنَ الطّاقِم"
              onClick={() => E(needsById.nurse)}
              color="gold"
            />
          </div>
          <div className="section-title">
            <h2>{"احْتِياجات سَرِيعَة"}</h2>
            <Link to="/patient/needs">
              {"عَرْض الكُلّ "}
              <Icon name="ChevronLeft" size={17} />
            </Link>
          </div>
          <div className="quick-grid">
            {needs.slice(0, 6).map((y) => (
              <ChoiceCard
                item={y}
                onSelect={() => {
                  (S(y.id), E(y));
                }}
                key={y.id}
              />
            ))}
          </div>
        </>
      )}
      <AboutShams mobile={!0} />
    </>
  );
}

function HomeAction({ title, sub, icon, color, onClick }) {
  return (
    <button className={"home-action " + color} onClick={onClick}>
      <div className="action-icon">
        <Icon name={icon} size={38} />
      </div>
      <div>
        <h2>{title}</h2>
        <p>{sub}</p>
      </div>
      <Icon name="ChevronLeft" size={22} className="action-arrow" />
    </button>
  );
}

export { Home };
