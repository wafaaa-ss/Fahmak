import { Circle, Diamond, Hexagon, Square, Pentagon, Octagon } from "lucide-react";
import { pictograms } from "../../data/pictograms.js";
import { useCommunication } from "../../context/useCommunication.js";
import { Icon } from "../ui/Icon.jsx";
import { AudioButton } from "../common/Buttons.jsx";

// Stable, neutral markers distinguish answers without guessing their meanings.
const symbols = [Circle, Square, Diamond, Hexagon, Pentagon, Octagon];
function ResponseSymbol({ position }) {
  const Shape = symbols[(position - 1) % symbols.length];
  return <span className="response-symbol">
    <Shape strokeWidth={1.6} />
    <span>{position.toLocaleString("ar-EG")}</span>
  </span>;
}

function Pictogram({ item, size = "normal" }) {
  const { prefs } = useCommunication();
  if (!prefs.pics) return null;
  if (item.combinedItems)
    return (
      <div className="combined-picture" aria-hidden="true">
        {item.combinedItems.map((h) => (
          <Pictogram item={h} size="mini" key={h.id} />
        ))}
      </div>
    );
  const r = pictograms[item.pictureId ?? item.id];
  return (
    <div
      className={
        "picture " +
        size +
        " pic-" +
        (item.category === "أعراض"
          ? "coral"
          : item.category === "تواصل"
            ? "gold"
            : "mint")
      }
      aria-hidden="true"
    >
      {item.position ? (
        <ResponseSymbol position={item.position} />
      ) : r ? (
        <svg viewBox="0 0 160 150" className="picture-svg">
          <g
            stroke="#264653"
            strokeWidth="3.4"
            strokeLinejoin="round"
            strokeLinecap="round"
            dangerouslySetInnerHTML={{
              __html: r,
            }}
          />
        </svg>
      ) : (
        <Icon
          name={item.icon || "MessageCircle"}
          size={size === "mini" ? 24 : 64}
        />
      )}
    </div>
  );
}

function ChoiceCard({
  item,
  present,
  selected = !1,
  onSelect,
  large = !1,
  active = !1,
  hidePicture = !1,
  disabled = !1,
}) {
  return (
    <div
      className={
        "choice " +
        (selected ? "selected " : "") +
        (active ? "scan-active " : "") +
        (large ? "choice-big " : "") +
        (item.urgent ? "urgent-choice" : "")
      }
    >
      <button
        type="button"
        className="choice-main"
        aria-pressed={selected}
        disabled={disabled}
        onClick={onSelect}
      >
        <span className="selection-ring">
          {selected && <Icon name="Check" size={18} />}
        </span>
        {!hidePicture && <Pictogram item={item} />}
        <span className="choice-label">
          {present?.(item.label).displayText ?? item.label}
        </span>
        {item.urgent && (
          <span className="mini-urgent">
            <Icon name="AlertTriangle" size={14} />
            {" مُهِمّ"}
          </span>
        )}
      </button>
      <AudioButton
        text={item.request || item.label}
        spoken={present?.(item.request || item.label)}
      />
    </div>
  );
}

export { Pictogram, ChoiceCard };
