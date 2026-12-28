import shamsWave from "../../assets/rafiq-wave.gif";
import { useCommunication } from "../../context/useCommunication.js";
import { AudioButton } from "./Buttons.jsx";

const mascotPositions = {
  welcome: [0, 0],
  listen: [33.333, 0],
  think: [66.667, 0],
  help: [100, 0],
  reassure: [0, 100],
  celebrate: [33.333, 100],
  clarify: [66.667, 100],
  wait: [100, 100],
};

function ShamsMascot({
  mood = "welcome",
  className = "",
  animated = !0,
  revision = 0,
}) {
  const { prefs } = useCommunication();
  if (!prefs.mascot) return null;
  let m = mascotPositions[mood] || mascotPositions.listen;
  return (
    <div
      className={
        "rafiq " +
        className +
        " mood-" +
        mood +
        (animated && !prefs.reduced ? " moving" : " still")
      }
      role="img"
      aria-label="شَمْس عصفور الشمس الفلسطيني"
      style={{
        "--px": m[0] + "%",
        "--py": m[1] + "%",
      }}
      key={mood + "-" + revision}
    >
      <div className="sprite" />
      {mood === "welcome" && animated && !prefs.reduced && (
        <img src={shamsWave} alt="" className="wave-bird" />
      )}
    </div>
  );
}

function GuidanceBubble({
  mood = "listen",
  text,
  sub,
  revision = 0,
  large = !1,
  mini = !1,
}) {
  const v = text + (sub ? " " + sub : "");
  return (
    <div
      className={
        "guide " + (large ? "guide-large " : "") + (mini ? "mini" : "")
      }
    >
      <ShamsMascot mood={mood} revision={revision} className="guide-actor" />
      <div className="guide-bubble" aria-label={v} key={text}>
        <div className="guide-text">{text}</div>
        {sub && <p>{sub}</p>}
      </div>
      <AudioButton text={v} />
    </div>
  );
}

export { ShamsMascot, GuidanceBubble };
