import { Button, AudioButton } from "../common/Buttons.jsx";
import { Icon } from "../ui/Icon.jsx";
import { Pictogram } from "./ChoiceCard.jsx";
import { useArabicPresentation } from "../../context/useArabicPresentation.js";

function MessageComposer({ items, remove, action, present, label = "مُتابَعَة" }) {
  const original = items.length
    ? items.map(({ request, label }) => request || label).join("، و")
    : "لِسَّا مَا اخْتَرْت";
  const presentMessage = useArabicPresentation([original]);
  return (
    <div className="composer">
      <div className="composer-content">
        <div className="composer-title">
          <span>{"رِسالْتِي"}</span>
          {items.length > 0 && (
            <span className="selected-count">{items.length}</span>
          )}
        </div>
        {items.length ? (
          <div className="chosen-tokens">
            {items.map((h) => (
              <div className="chosen-token" key={h.id}>
                <Pictogram item={h} size="mini" />
                <span>{present?.(h.label).displayText ?? h.label}</span>
                <button
                  aria-label={"إِزالَة " + (present?.(h.label).displayText ?? h.label)}
                  onClick={() => remove(h)}
                >
                  <Icon name="X" size={17} />
                </button>
              </div>
            ))}
          </div>
        ) : (
          <p className="sub">{"اِخْتار اللِّي بِدَّك تِحْكِيه."}</p>
        )}
      </div>
      <AudioButton text={original} spoken={presentMessage(original)} />
      <Button disabled={!items.length} onClick={action} icon="Check">
        {label}
      </Button>
    </div>
  );
}

export { MessageComposer };
