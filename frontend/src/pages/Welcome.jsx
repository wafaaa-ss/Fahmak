import * as React from "react";
import { useNavigate } from "react-router";
import { useCommunication } from "../context/useCommunication.js";
import { Header } from "../layouts/PatientLayout.jsx";
import { Icon } from "../components/ui/Icon.jsx";
import { Button } from "../components/common/Buttons.jsx";
import { ShamsMascot } from "../components/common/ShamsMascot.jsx";
import { introduction } from "../data/welcome.js";
import { welcome } from "../data/shamsAudio.json";

const slogan = introduction.find((item) => item.slogan);
const bubbles = introduction.map(({ text, displayText }) => displayText ?? text);
const bubbleClasses = ["line-0", "line-1", "", "line-2"];

function Welcome() {
  const { prefs, play, audio, stopAudio, setAssessment } = useCommunication();
  const navigate = useNavigate();
  const [progress, setProgress] = React.useState(0);
  const [showAll, setShowAll] = React.useState(!prefs.introNarration);
  const initialTimer = React.useRef(null);
  const lineIndex =
    progress >= 1
      ? introduction.length
      : welcome.wordStarts.findLastIndex(([start]) => progress >= start);
  const line = introduction[lineIndex];
  const mood = showAll ? "listen" : (line?.mood ?? "listen");
  const count = welcome.wordStarts[lineIndex]?.filter(
    (time) => time <= progress,
  ).length;
  const reduced =
    prefs.reduced ||
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const partialText = reduced
    ? bubbles[lineIndex]
    : bubbles[lineIndex]?.split(" ").slice(0, count).join(" ");

  const stopIntroduction = React.useCallback(() => {
    clearTimeout(initialTimer.current);
    stopAudio();
  }, [stopAudio]);

  const startIntroduction = React.useCallback(
    (quiet) => {
      stopIntroduction();
      setProgress(0);
      setShowAll(false);
      play(introduction[0].text, quiet, {
        welcome: true,
        onProgress: setProgress,
        onEnd: () => setProgress(1),
        onError: () => setShowAll(true),
      });
    },
    [play, stopIntroduction],
  );

  React.useEffect(() => {
    if (prefs.introNarration) {
      initialTimer.current = setTimeout(() => startIntroduction(true), 0);
    }
    return stopIntroduction;
  }, [prefs.introNarration, startIntroduction, stopIntroduction]);

  function enter(customize) {
    stopIntroduction();
    if (customize) setAssessment({});
    navigate(customize ? "/patient/assessment" : "/patient/home");
  }

  function showIntroduction() {
    setShowAll(true);
    stopIntroduction();
  }

  const audioActive = audio.state === "playing" || audio.state === "loading";

  function toggleNarration() {
    if (audioActive) {
      showIntroduction();
    } else {
      startIntroduction(false);
    }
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
                {slogan.text}
              </span>
            </div>
            <div className="intro-conversation" aria-label="تَرْحِيب شَمْس">
              {bubbles.map((text, cue) => {
                const active = cue === lineIndex && !showAll;
                return (
                  <div
                    className={`chat-welcome ${bubbleClasses[cue]}${!showAll && cue > lineIndex ? " unrevealed" : ""}`}
                    key={text}
                  >
                    {showAll || cue < lineIndex
                      ? text
                      : active
                        ? partialText
                        : ""}
                    {active && (
                      <span className="typing">
                        <i />
                        <i />
                        <i />
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
            <div className="welcome-audio">
              <Button
                kind="quiet"
                icon={audioActive ? "Square" : "Volume2"}
                onClick={toggleNarration}
              >
                {audioActive ? "إِيقاف الصَّوْت" : "اِسْمَع شَمْس مِن الأَوَّل"}
              </Button>
              {lineIndex < introduction.length && !showAll && (
                <button className="text-btn" onClick={showIntroduction}>
                  {"عَرْض النَّصّ كامِلًا"}
                </button>
              )}
            </div>
            <div className="welcome-role-actions">
              <Button
                className="full entry-choice"
                icon="Settings2"
                onClick={() => enter(!0)}
              >
                <span className="entry-main">{"خَلِّينا نِخَصِّص تَجْرِبَتَك"}</span>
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
          {prefs.mascot && (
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
          )}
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
