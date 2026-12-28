import * as React from "react";
import { useNavigate } from "react-router";
import { useCommunication } from "../context/useCommunication.js";
import { Header } from "../layouts/PatientLayout.jsx";
import { Icon } from "../components/ui/Icon.jsx";
import { Button } from "../components/common/Buttons.jsx";
import { ShamsMascot } from "../components/common/ShamsMascot.jsx";
let allowInitialNarration = ["", "#", "#/"].includes(window.location.hash);
const introduction = [
  {
    text: "مَرْحَبًا! أَنا شَمْس.",
    mood: "welcome",
  },
  {
    text: "أَنا مَعَك، عَشان تْعَبِّر عَن اللِّي بِدَّك يَاه بِالصُّوَر أَو بِالصَّوْت.",
    mood: "help",
  },
  {
    text: "جاهِز نْبَلِّش سَوا؟",
    mood: "listen",
  },
];
function Welcome() {
  const { prefs, play, audio, stopAudio } = useCommunication();
  const navigate = useNavigate();
  const [lineIndex, setLineIndex] = React.useState(0);
  const [partialText, setPartialText] = React.useState("");
  const [mood, setMood] = React.useState("welcome");
  const [replayId, setReplayId] = React.useState(0);
  const [showAll, setShowAll] = React.useState(false);

  React.useEffect(() => {
    if (showAll) return;
    const narrate =
      replayId > 0 || (allowInitialNarration && prefs.introNarration);
    const reducedMotion =
      prefs.reduced ||
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let disposed = false;
    let lineTimer, textTimer, voiceTimer;

    function revealLine(index) {
      if (disposed) return;
      if (index === introduction.length) {
        setLineIndex(index);
        setMood("listen");
        return;
      }

      const line = introduction[index];
      const words = line.text.split(" ");
      const estimate = Math.max(1800, (words.length * 530) / prefs.rate);
      let revealed = 0;
      let finished = false;
      setMood(line.mood);
      setLineIndex(index);

      function showNextWord() {
        if (disposed || finished) return;
        revealed += 1;
        setPartialText(
          reducedMotion ? line.text : words.slice(0, revealed).join(" "),
        );
        if (!reducedMotion && revealed < words.length) {
          textTimer = setTimeout(showNextWord, estimate / words.length);
        }
      }

      function finishLine() {
        if (disposed || finished) return;
        finished = true;
        clearTimeout(textTimer);
        clearTimeout(voiceTimer);
        setPartialText(line.text);
        lineTimer = setTimeout(() => revealLine(index + 1), 500);
      }

      function finishByTimer(delay) {
        clearTimeout(voiceTimer);
        voiceTimer = setTimeout(finishLine, delay);
      }

      showNextWord();
      finishByTimer(estimate + 500);
      if (narrate) {
        play(line.text, replayId === 0 || index > 0, {
          onStart: () => finishByTimer(Math.max(12000, estimate * 3)),
          onBoundary: ({ charIndex }) => {
            if (!disposed && !finished && charIndex > 0 && !reducedMotion) {
              const nextSpace = line.text.indexOf(" ", charIndex);
              setPartialText(
                nextSpace < 0 ? line.text : line.text.slice(0, nextSpace),
              );
            }
          },
          onEnd: finishLine,
          onError: () => finishByTimer(estimate + 500),
        });
      }
    }

    allowInitialNarration = false;
    lineTimer = setTimeout(() => revealLine(0), 180);
    return () => {
      disposed = true;
      clearTimeout(lineTimer);
      clearTimeout(textTimer);
      clearTimeout(voiceTimer);
      stopAudio();
    };
  }, [
    replayId,
    showAll,
    prefs.reduced,
    prefs.introNarration,
    prefs.rate,
    play,
    stopAudio,
  ]);

  function enter(customize) {
    stopAudio();
    navigate("/patient/onboarding", { state: { customize } });
  }

  function showIntroduction() {
    setShowAll(true);
    setMood("listen");
    stopAudio();
  }

  function toggleNarration() {
    if (audio.state === "playing") {
      showIntroduction();
      return;
    }
    setShowAll(false);
    setReplayId((count) => count + 1);
  }

  return (
    <>
      <Header />
      <main className="welcome-main" id="main-content" tabIndex={-1}>
        <h1 className="visually-hidden">فاهمك</h1>
        <section className="welcome-grid">
          <div className="welcome-copy">
            <div className="welcome-brand-line">
              <span className="soft-tag">
                <Icon name="HeartHandshake" size={18} />
                {" تَواصُل أَسْهَل، إِنْسان لِإِنْسان"}
              </span>
            </div>
            <div className="intro-conversation" aria-label="ترحيب شَمْس">
              {introduction.map((P, ee) => (
                <div
                  className={
                    "chat-welcome line-" +
                    ee +
                    " " +
                    (!showAll && ee > lineIndex ? "unrevealed" : "")
                  }
                  key={ee}
                >
                  {ee < lineIndex || showAll
                    ? P.text
                    : ee === lineIndex
                      ? partialText
                      : ""}
                  {ee === lineIndex &&
                    lineIndex < introduction.length &&
                    !showAll && (
                      <span className="typing">
                        <i />
                        <i />
                        <i />
                      </span>
                    )}
                </div>
              ))}
            </div>
            <div className="welcome-audio">
              <Button
                kind="quiet"
                icon={audio.state === "playing" ? "Square" : "Volume2"}
                onClick={toggleNarration}
              >
                {audio.state === "playing" ? "إِيقاف الصَّوْت" : "اِسْمَع شَمْس"}
              </Button>
              {lineIndex < introduction.length && !showAll && (
                <button className="text-btn" onClick={showIntroduction}>
                  {"عَرْض الكَلام كامِل"}
                </button>
              )}
            </div>
            <div className="welcome-role-actions">
              <Button
                className="full entry-choice"
                icon="Settings2"
                onClick={() => enter(!0)}
              >
                <span className="entry-main">{"خَلِّينا نُخَصِّص تَجْرِبْتَك"}</span>
                <small>{"٩ أَسْئِلَة بَسِيطَة عَشان نِخْتار الطَّرِيقَة اللِّي بِتْرِيحَك."}</small>
              </Button>
              <Button
                kind="secondary"
                className="full entry-choice"
                icon="ChevronLeft"
                onClick={() => enter(!1)}
              >
                <span className="entry-main">{"بِدِّي أَبْدَأ مُباشَرَةً"}</span>
                <small>{"تَواصَل هَلَّق، وَغَيِّر الإِعْدادات بِأَيّ وَقْت."}</small>
              </Button>
            </div>
          </div>
          <div className="welcome-art">
            <div className="hero-orbit ring1" />
            <div className="hero-orbit ring2" />
            <span className="float-symbol one">
              <Icon name="MessageCircle" size={35} />
            </span>
            <span className="float-symbol two">
              <Icon name="HeartHandshake" size={31} />
            </span>
            <span className="float-symbol three">
              <Icon name="Volume2" size={28} />
            </span>
            <ShamsMascot mood={mood} className="hero-bird" />
            <div className="rafiq-name">{"شَمْس"}</div>
          </div>
        </section>
        <div className="welcome-trust">
          <span>
            <Icon name="ShieldCheck" size={18} />
            {" تَواصُل تَحْت سَيْطَرْتَك"}
          </span>
          <span>
            <Icon name="Accessibility" size={18} />
            {" واجِهَة بِتْتَكَيَّف مَعَك"}
          </span>
          <span>
            <Icon name="AudioLines" size={18} />
            {" صُوَر وَنَصّ وَصَوْت"}
          </span>
        </div>
      </main>
    </>
  );
}
export { Welcome };
