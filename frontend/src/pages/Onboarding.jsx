import * as React from "react";
import { useNavigate, useLocation } from "react-router";
import { useCommunication } from "../context/useCommunication.js";
import {
  defaultPreferences,
  assessmentQuestions,
  recommendPreferences,
  describePreferences,
} from "../data/communication.js";
import { Header } from "../layouts/PatientLayout.jsx";
import {
  PageHeading,
  Panel,
  ProgressIndicator,
} from "../components/common/Feedback.jsx";
import { GuidanceBubble } from "../components/common/ShamsMascot.jsx";
import { Icon } from "../components/ui/Icon.jsx";
import { Button } from "../components/common/Buttons.jsx";
import { SingleSwitchScanner } from "../components/accessibility/SingleSwitchScanner.jsx";
import { ChoiceCard } from "../components/communication/ChoiceCard.jsx";
import { AccessibilitySettings } from "../components/accessibility/Preferences.jsx";
function OptionalName() {
  var y;
  const { patient, updatePatient, setAssessment, setPrefs } =
      useCommunication(),
    navigate = useNavigate(),
    location = useLocation(),
    [name, setName] = React.useState(patient.name || ""),
    customize = ((y = location.state) == null ? void 0 : y.customize) !== !1;
  function finishName(N = !1) {
    (updatePatient(patient.id, {
      name: N ? "" : name.trim(),
    }),
      setAssessment({}),
      customize
        ? navigate("/patient/assessment")
        : (setPrefs((L) => ({
            ...defaultPreferences,
            introNarration: L.introNarration,
            high: !1,
          })),
          navigate("/patient/home")));
  }
  return (
    <>
      <Header />
      <main
        className="onboarding name-onboarding"
        id="main-content"
        tabIndex={-1}
      >
        <PageHeading title="" back="/" />
        <GuidanceBubble
          mood="welcome"
          text="أَهْلًا وَسَهْلًا! كِيف أُنَادِيك؟"
          sub="إِذا بِتْحِبّ، اِكْتُب اسْمَك. مِش ضَرُورِي."
          large={!0}
        />
        <Panel className="name-panel">
          <label className="field">
            <span>
              {"الاسْم "}
              <span className="optional-label">{"(اخْتِيارِيّ)"}</span>
            </span>
            <input
              autoComplete="off"
              maxLength={50}
              placeholder="اِكْتُب اسْمَك هُون"
              value={name}
              onChange={(N) => setName(N.target.value)}
              onKeyDown={(N) => {
                N.key === "Enter" && finishName();
              }}
            />
          </label>
          <p className="sub">
            <Icon name="ShieldCheck" size={18} />
            {" اسْمَك لِلتَّرْحِيب فَقَط. فِي النُّسْخَة التَّجْرِيبِيَّة، اسْتَخْدِم اسْمًا مُسْتَعارًا."}
          </p>
        </Panel>
        <div className="onboard-actions">
          <Button
            onClick={() => finishName()}
            className="full"
            icon="ChevronLeft"
          >
            {customize ? "نِخَصِّص تَجْرِبْتَك" : "نَبْدَأ التَّواصُل"}
          </Button>
          <button className="text-btn" onClick={() => finishName(!0)}>
            {"تَخَطِّي الاسْم"}
          </button>
        </div>
      </main>
    </>
  );
}
function Assessment() {
  var V;
  const { assessment, setAssessment, prefs } = useCommunication(),
    navigate = useNavigate(),
    location = useLocation(),
    [step, setStep] = React.useState(0),
    [revision, setRevision] = React.useState(0);
  let question = assessmentQuestions[step],
    answer = assessment[question.key];
  const choices = [
    {
      id: "yes",
      label: "نَعَم، بَقْدَر",
      icon: "Check",
      category: "رد",
      request: "نَعَم، بَقْدَر",
    },
    {
      id: "no",
      label: "لَأ، بِصْعَب عَلَيّ",
      icon: "X",
      category: "رد",
      request: "لَأ، بِصْعَب عَلَيّ",
    },
    {
      id: "unsure",
      label: "مِش مُتْأَكِّد",
      icon: "HelpCircle",
      category: "رد",
      request: "مش متأكد",
    },
  ];
  function next(U = !1) {
    (U &&
      setAssessment({
        ...assessment,
        [question.key]: "unsure",
      }),
      step === assessmentQuestions.length - 1
        ? navigate("/patient/recommendation")
        : (setStep((O) => O + 1),
          setRevision(0),
          window.scrollTo({
            top: 0,
            behavior: "instant",
          })));
  }
  return (
    <>
      <Header />
      <main className="onboarding assessment" id="main-content" tabIndex={-1}>
        <PageHeading
          title=""
          back={step === 0 ? "/patient/onboarding" : void 0}
        />
        <ProgressIndicator
          current={step + 1}
          total={assessmentQuestions.length}
          label="خَلِّينا نِخْتار طَرِيقَة التَّواصُل"
        />
        {((V = location.state) == null ? void 0 : V.assisted) && (
          <span className="soft-tag">
            <Icon name="HandHelping" size={16} />
            {" تقييم بمساعدة الطاقم"}
          </span>
        )}
        <GuidanceBubble
          mood={answer === "no" ? "reassure" : answer ? "help" : "listen"}
          revision={revision}
          text={question.q}
          sub={question.hint}
          large={!0}
        />
        <div className="assessment-art">
          <Icon name={question.icon} size={54} />
        </div>
        {answer && (
          <div className="selection-feedback">
            <Icon name="CheckCircle2" size={19} />
            {answer === "no" ? "وَلا يِهِمَّك، مِنْكَيِّفْها إِلَك." : "تَمام، سَجَّلْت اخْتِيارَك."}
          </div>
        )}
        {prefs.single ? (
          <SingleSwitchScanner
            items={[
              ...(answer
                ? [
                    {
                      id: "__next",
                      label: "مُتابَعَة",
                      icon: "Check",
                    },
                  ]
                : []),
              ...choices,
              {
                id: "__skip",
                label: "تخطّي السؤال",
                icon: "SkipForward",
              },
            ]}
            onSelect={(U) => {
              if (U.id === "__next") return next();
              if (U.id === "__skip") return next(!0);
              (setAssessment({
                ...assessment,
                [question.key]: U.id,
              }),
                setRevision((O) => O + 1));
            }}
          />
        ) : (
          <div className="assessment-options">
            {choices.map((U) => (
              <ChoiceCard
                item={U}
                selected={answer === U.id}
                onSelect={() => {
                  (setAssessment({
                    ...assessment,
                    [question.key]: U.id,
                  }),
                    setRevision((O) => O + 1));
                }}
                hidePicture={!0}
                key={U.id}
              />
            ))}
          </div>
        )}
        <div className="onboard-actions row">
          <Button
            kind="secondary"
            disabled={step === 0}
            onClick={() => {
              (setStep((U) => U - 1),
                window.scrollTo({
                  top: 0,
                  behavior: "instant",
                }));
            }}
          >
            {"السّابِق"}
          </Button>
          <Button className="grow" disabled={!answer} onClick={() => next()}>
            {step === assessmentQuestions.length - 1
              ? "شُوف الطَّرِيقَة المُناسِبَة"
              : "مُتابَعَة"}
          </Button>
        </div>
        <button className="text-btn center" onClick={() => next(!0)}>
          {"مِش مُتْأَكِّد / تخطّي السؤال"}
        </button>
      </main>
    </>
  );
}
function Recommendation() {
  const { assessment, setPrefs, patient, updatePatient } = useCommunication(),
    navigate = useNavigate(),
    [recommended, setRecommended] = React.useState(() =>
      recommendPreferences(assessment),
    ),
    [expanded, setExpanded] = React.useState(!1),
    description = describePreferences(recommended);
  function startCommunication() {
    (setPrefs(recommended),
      updatePatient(patient.id, {
        assessment: {
          ...assessment,
        },
        prefs: recommended,
      }),
      navigate("/patient/home"));
  }
  return (
    <>
      <Header />
      <main className="onboarding" id="main-content" tabIndex={-1}>
        <ProgressIndicator current={3} total={3} label="تَجْرِبْتَك جاهِزَة" />
        <GuidanceBubble
          mood="celebrate"
          text="تَمام! لَقِينا طَرِيقَة بِتْناسِبَك."
          sub="بِتْقْدَر تْعَدِّلْها بِأَيّ وَقْت."
          large={!0}
        />
        <Panel className="recommended-card">
          <div className="recommend-icon">
            <Icon name="Accessibility" size={38} />
          </div>
          <div>
            <small>{"طَرِيقَة التَّواصُل المُقْتَرَحَة"}</small>
            <h2>{description}</h2>
            <div className="chips">
              <span>{recommended.pics ? "صور واضحة" : "نص واضح"}</span>
              <span>{recommended.large ? "أزرار كبيرة" : "أزرار عادية"}</span>
              {recommended.audio && <span>{"صوت اختياري"}</span>}
              {recommended.single && <span>{"زر واحد"}</span>}
            </div>
          </div>
        </Panel>
        <Panel>
          <button className="disclosure" onClick={() => setExpanded(!expanded)}>
            <Icon name="Settings2" />
            {" مراجعة الإعدادات وتعديلها "}
            <Icon name={expanded ? "ChevronUp" : "ChevronDown"} />
          </button>
          {expanded && (
            <AccessibilitySettings
              prefs={recommended}
              onChange={setRecommended}
            />
          )}
        </Panel>
        <div className="onboard-actions">
          <Button className="full" onClick={startCommunication}>
            {"اِبْدَأ التَّواصُل"}
          </Button>
          <Button
            kind="secondary"
            className="full"
            onClick={() => navigate("/patient/assessment")}
          >
            {"راجِع إِجاباتِي"}
          </Button>
        </div>
      </main>
    </>
  );
}
export { OptionalName, Assessment, Recommendation };
