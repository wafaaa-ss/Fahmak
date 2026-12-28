import { guidance } from "../data/guidance.js";
import * as React from "react";
import { useNavigate } from "react-router";
import { useCommunication } from "../context/useCommunication.js";
import { useMessageReview } from "../context/useMessageReview.js";
import {
  needsById,
  bodyLocations,
  quickNeedIds,
} from "../data/communication.js";
import { ProgressIndicator, Panel } from "../components/common/Feedback.jsx";
import { GuidanceBubble } from "../components/common/ShamsMascot.jsx";
import { SingleSwitchScanner } from "../components/accessibility/SingleSwitchScanner.jsx";
import { ChoiceCard } from "../components/communication/ChoiceCard.jsx";
import { Button } from "../components/common/Buttons.jsx";
function Pain() {
  const { openReview, restoredDraft } = useMessageReview();
  const { prefs } = useCommunication(),
    navigate = useNavigate(),
    restored = restoredDraft?.restoreDetails,
    [step, setStep] = React.useState(restored?.severity ? 1 : 0),
    [location, setLocation] = React.useState(restored?.location ?? null),
    [severity, setSeverity] = React.useState(restored?.severity ?? null),
    [score, setScore] = React.useState(restored?.score ?? null);
  function reviewMessage() {
    if (!location || !severity) return;
    const N =
      severity.value === 0
        ? "مَا فِي وَجَع"
        : location.request +
          "، الْوَجَع " +
          severity.label +
          (score !== null ? "، " + score + " مِن 10" : "");
    openReview({
      type: "request",
      items: [
        location,
        {
          id: severity.id,
          label: severity.label,
          icon: severity.face,
        },
      ],
      text: N,
      urgent: severity.id === "severe",
      restoreDetails: { location, severity, score },
    });
  }
  return (
    <>
      <ProgressIndicator
        current={step + 1}
        total={3}
        label="اِحْكِيلْنا عَن الوَجَع"
      />
      <GuidanceBubble
        mood={location ? "reassure" : "listen"}
        {...(step === 0 ? guidance.pain : guidance.severity)}
      />
      {step === 0 ? (
        <div className="pain-layout">
          <Panel className="body-panel">
            <BodyDiagram
              value={location == null ? void 0 : location.id}
              onSelect={(N) => setLocation(needsById[N])}
            />
            <p>{"اِخْتَار مَكَان الْوَجَع عَلَى الرَّسْم"}</p>
          </Panel>
          <div>
            {prefs.single ? (
              <SingleSwitchScanner
                items={[
                  ...(location
                    ? [
                        {
                          id: "__next",
                          label: "مُتابَعَة",
                          icon: "Check",
                        },
                      ]
                    : []),
                  ...bodyLocations,
                ]}
                onSelect={(N) =>
                  N.id === "__next" ? setStep(1) : setLocation(N)
                }
              />
            ) : (
              <div className="pain-choices">
                {bodyLocations.map((N) => (
                  <ChoiceCard
                    item={N}
                    selected={
                      (location == null ? void 0 : location.id) === N.id
                    }
                    onSelect={() => setLocation(N)}
                    key={N.id}
                  />
                ))}
              </div>
            )}
          </div>
        </div>
      ) : (
        <>
          {prefs.single ? (
            <SingleSwitchScanner
              items={[
                ...(severity
                  ? [
                      {
                        id: "__review",
                        label: "راجِع رِسالْتِي",
                        icon: "Check",
                      },
                    ]
                  : []),
                ...quickNeedIds.map((N) => ({
                  ...N,
                  icon: N.face,
                  request: N.label,
                })),
                {
                  id: "__back",
                  label: "رُجُوع",
                  icon: "ChevronRight",
                },
              ]}
              onSelect={(N) => {
                if (N.id === "__review") return reviewMessage();
                if (N.id === "__back") return setStep(0);
                (setSeverity(N), setScore(N.value));
              }}
            />
          ) : (
            <>
              <div className="severity-grid">
                {quickNeedIds.map((N) => (
                  <ChoiceCard
                    item={{
                      ...N,
                      icon: N.face,
                      request: N.label,
                      category: "أعراض",
                    }}
                    selected={
                      (severity == null ? void 0 : severity.id) === N.id
                    }
                    onSelect={() => {
                      (setSeverity(N), setScore(N.value));
                    }}
                    key={N.id}
                  />
                ))}
              </div>
              <Panel className="scale-panel">
                <div className="head-row">
                  <h3>{"مِقْيَاس مِن ٠ إِلَى ١٠ (اخْتِيَارِيّ)"}</h3>
                  <span className="scale-value">
                    {score === null ? "—" : score}
                  </span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="10"
                  aria-label="دَرَجَة الْوَجَع مِن صِفْر إِلَى عَشَرَة"
                  value={score ?? 0}
                  onChange={(N) => {
                    let L = +N.target.value;
                    (setScore(L),
                      setSeverity(
                        quickNeedIds[L === 0 ? 0 : L < 4 ? 1 : L < 7 ? 2 : 3],
                      ));
                  }}
                />
                <div className="row justify-between">
                  <span>{"مَا فِي وَجَع"}</span>
                  <span>{"وَجَع شَدِيد"}</span>
                </div>
              </Panel>
            </>
          )}
        </>
      )}
      <div className="onboard-actions row">
        <Button
          kind="secondary"
          onClick={() => (step ? setStep(0) : navigate("/patient/home"))}
        >
          {"رُجُوع"}
        </Button>
        <Button
          className="grow"
          disabled={step === 0 ? !location : !severity}
          onClick={() => (step === 0 ? setStep(1) : reviewMessage())}
        >
          {step === 0 ? "مُتابَعَة" : "راجِع رِسالْتِي"}
        </Button>
      </div>
    </>
  );
}
function BodyDiagram({ value, onSelect }) {
  const points = {
    head: [50, 9],
    chest: [50, 29],
    abdomen: [50, 43],
    back: [69, 35],
    arms: [20, 44],
    legs: [50, 73],
  };
  return (
    <div className="body-diagram">
      <svg viewBox="0 0 200 350" aria-hidden="true">
        <g
          fill="#d9eee4"
          stroke="#448978"
          strokeWidth="2.5"
          strokeLinejoin="round"
        >
          <ellipse cx="100" cy="34" rx="23" ry="27" />
          <path d="M73 62Q100 52 127 62L146 82 168 164Q171 178 160 181 152 182 148 169L125 115 124 185 132 249 128 326Q126 339 113 337L101 264 100 201 98 264 86 337Q73 339 71 326L68 249 76 185 75 115 52 169Q48 182 40 181 29 178 32 164L54 82Z" />
        </g>
        <path
          d="M76 121h48M76 167h48M100 62v138"
          stroke="#8bbbae"
          fill="none"
          strokeDasharray="4 5"
        />
      </svg>
      {Object.entries(points).map(([r, [h, m]]) => (
        <button
          style={{
            left: h + "%",
            top: m + "%",
          }}
          className={"body-hotspot " + (value === r ? "active" : "")}
          aria-label={needsById[r].label}
          aria-pressed={value === r}
          onClick={() => onSelect(r)}
          key={r}
        >
          <span />
        </button>
      ))}
    </div>
  );
}
export { Pain };
