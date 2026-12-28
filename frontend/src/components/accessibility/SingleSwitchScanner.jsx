import * as React from "react";
import { useCommunication } from "../../context/useCommunication.js";
import { Panel } from "../common/Feedback.jsx";
import { Icon } from "../ui/Icon.jsx";
import { Pictogram } from "../communication/ChoiceCard.jsx";
import { AudioButton, Button } from "../common/Buttons.jsx";
function SingleSwitchScanner({ items, onSelect }) {
  const { prefs, stopAudio } = useCommunication(),
    [position, setPosition] = React.useState(0),
    [paused, setPaused] = React.useState(!1),
    activeIndex = Math.min(position, Math.max(0, items.length - 1)),
    currentItem = items[activeIndex],
    selectCurrent = React.useCallback(
      () => currentItem && onSelect(currentItem),
      [currentItem, onSelect],
    ),
    currentId = currentItem?.id;
  return (
    React.useEffect(() => {
      if (!items.length || paused) return;
      const y = setInterval(
        () => setPosition((N) => (N + 1) % items.length),
        prefs.scanSpeed * 1e3,
      );
      return () => clearInterval(y);
    }, [items.length, prefs.scanSpeed, paused]),
    React.useEffect(() => () => stopAudio(), [currentId, stopAudio]),
    React.useEffect(() => {
      const y = (N) => {
        var L;
        N.code === "Space" &&
          !["INPUT", "TEXTAREA", "BUTTON", "SELECT"].includes(
            (L = document.activeElement) == null ? void 0 : L.tagName,
          ) &&
          (N.preventDefault(), selectCurrent());
      };
      return (
        window.addEventListener("keydown", y),
        () => window.removeEventListener("keydown", y)
      );
    }, [selectCurrent]),
    currentItem ? (
      <Panel className="scan-panel">
        <div className="head-row">
          <span className="status status-awaiting">
            <Icon name="CircleDot" size={16} />
            {" المسح المتتابع"}
          </span>
          <span>
            {activeIndex + 1}
            {" / "}
            {items.length}
          </span>
        </div>
        <div className="scan-focus" aria-live="polite">
          <Pictogram item={currentItem} />
          <h2>{currentItem.label}</h2>
          <AudioButton text={currentItem.request || currentItem.label} />
        </div>
        <Button
          className="full scan-select"
          icon="Check"
          onClick={selectCurrent}
        >
          {"بختار هذا"}
        </Button>
        <div className="row wrap scanner-controls">
          <Button
            kind="secondary"
            icon={paused ? "Play" : "Pause"}
            onClick={() => setPaused((y) => !y)}
          >
            {paused ? "مُتابَعَة" : "إيقاف مؤقت"}
          </Button>
          <Button
            kind="secondary"
            icon="RotateCcw"
            onClick={() => {
              (setPosition(0), setPaused(!1));
            }}
          >
            {"من البداية"}
          </Button>
          <Button
            kind="secondary"
            icon="SkipForward"
            onClick={() => setPosition((activeIndex + 1) % items.length)}
          >
            {"التّالِي"}
          </Button>
        </div>
        <p className="sub muted">
          {"زر مسافة أو زر «بختار هذا» للاختيار. التأكيد خطوة منفصلة."}
        </p>
      </Panel>
    ) : null
  );
}
export { SingleSwitchScanner };
