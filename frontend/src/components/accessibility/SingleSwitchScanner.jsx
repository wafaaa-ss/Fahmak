import { useScan } from "./useScan.js";
import { Panel } from "../common/Feedback.jsx";
import { Icon } from "../ui/Icon.jsx";
import { Pictogram } from "../communication/ChoiceCard.jsx";
import { AudioButton, Button } from "../common/Buttons.jsx";
function SingleSwitchScanner({ items: options, onSelect, present, multi, onDouble, isSelected }) {
  const items = options.filter((item) => !item.hidden && !item.disabled);
  const { activeIndex, currentItem, selectCurrent, paused, setPaused, setPosition, restart } =
    useScan(items, onSelect, present, multi, onDouble);
  return currentItem ? (
      <Panel className="scan-panel">
        <div className="head-row">
          <span className="status status-awaiting">
            <Icon name="CircleDot" size={16} />
            {" الْمَسْح الْمُتَتَابِع"}
          </span>
          <span>
            {activeIndex + 1}
            {" / "}
            {items.length}
          </span>
        </div>
        <div className="scan-focus" aria-live="polite">
          <Pictogram item={currentItem} />
          <h2>
            {present?.(currentItem.label).displayText ?? currentItem.label}
          </h2>
          {isSelected?.(currentItem) && <strong>✓ مُختار</strong>}
          <AudioButton
            text={currentItem.label}
            spoken={present?.(currentItem.label)}
          />
        </div>
        <Button
          className="full scan-select"
          icon="Check"
          onClick={selectCurrent}
        >
          {"بَخْتار هَذا"}
        </Button>
        <div className="row wrap scanner-controls">
          <Button
            kind="secondary"
            icon={paused ? "Play" : "Pause"}
            onClick={() => setPaused((y) => !y)}
          >
            {paused ? "مُتابَعَة" : "إِيقاف مُؤَقَّت"}
          </Button>
          <Button
            kind="secondary"
            icon="RotateCcw"
            onClick={() => {
              setPosition(0);
              setPaused(false);
              restart();
            }}
          >
            {"مِنَ الْبِدَايَة"}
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
          {multi && "ضغطة لتحديد الخيار أو إلغائه. بعد تحديد الإجابات اضغط مرتين لمراجعتها. "}
          {"اِضْغَط زِرّ المَسافَة أَو «بَخْتار هَذا»."}
        </p>
      </Panel>
    ) : null;
}
export { SingleSwitchScanner };
