import shamsIcon from "../../assets/shams-icon.png";
import { Link } from "react-router";
import { Icon } from "../ui/Icon.jsx";
import { useCommunication } from "../../context/useCommunication.js";

function Brand() {
  return (
    <Link to="/" className="brand" aria-label="فاهمك، الرَّئِيسِيَّة">
      <div className="brand-icon">
        <img src={shamsIcon} alt="" />
      </div>
      <span>
        <b>{"فاهمك"}</b>
        <small>{"FAHMAK"}</small>
      </span>
    </Link>
  );
}

function Button({ children, icon, kind = "primary", className = "", ...h }) {
  return (
    <button type="button" className={"btn " + kind + " " + className} {...h}>
      {icon && <Icon name={icon} size={22} />}
      <span>{children}</span>
    </button>
  );
}

function AudioButton({ text, quiet = !1, label = "اِسْتَمِع", compact = !0 }) {
  const { play, audio, stopAudio } = useCommunication(),
    p =
      (audio == null ? void 0 : audio.text) === text &&
      audio.state === "playing";
  return (
    <button
      type="button"
      className={
        "audio " + (p ? "playing" : "") + (compact ? "" : " audio-text")
      }
      aria-label={(p ? "إيقاف: " : label + ": ") + text}
      title={p ? "إيقاف الصوت" : label}
      onClick={(x) => {
        (x.stopPropagation(), p ? stopAudio() : play(text, quiet));
      }}
    >
      <Icon name={p ? "Square" : "Volume2"} size={21} />
      {!compact && <span>{p ? "إيقاف" : label}</span>}
    </button>
  );
}

export { Brand, Button, AudioButton };
