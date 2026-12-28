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

function AudioButton({
  text,
  spoken,
  quiet = !1,
  label = "اِسْتَمِع",
  compact = !0,
}) {
  const { play, audio, stopAudio } = useCommunication();
  const loading = audio.text === text && audio.state === "loading";
  const playing = audio.text === text && audio.state === "playing";
  const active = loading || playing;
  const actionLabel = loading
    ? "إِلْغاء تَحْمِيل الصَّوْت"
    : playing
      ? "إِيقَاف الصَّوْت"
      : label;
  return (
    <button
      type="button"
      className={
        "audio " + (active ? "playing" : "") + (compact ? "" : " audio-text")
      }
      aria-label={actionLabel + ": " + (spoken?.displayText ?? text)}
      aria-busy={loading}
      title={actionLabel}
      onClick={(event) => {
        event.stopPropagation();
        if (active) stopAudio();
        else play(text, quiet, { spoken });
      }}
    >
      <Icon
        name={loading ? "AudioLines" : playing ? "Square" : "Volume2"}
        size={21}
      />
      {!compact && (
        <span>{loading ? "جارٍ التَّحْميل" : playing ? "إِيقاف" : label}</span>
      )}
    </button>
  );
}

export { Brand, Button, AudioButton };
