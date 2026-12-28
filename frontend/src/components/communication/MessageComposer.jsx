import { Button, AudioButton } from "../common/Buttons.jsx";
import { Icon } from "../ui/Icon.jsx";
import { Pictogram } from "./ChoiceCard.jsx";
function MessageComposer({ items, remove, action, label = "مُتابَعَة" }) {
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
                <span>{h.label}</span>
                <button
                  aria-label={"إزالة " + h.label}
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
      <AudioButton
        text={
          items.length
            ? items.map((h) => h.request || h.label).join("، و")
            : "لسّا ما اخترت"
        }
      />
      <Button disabled={!items.length} onClick={action} icon="Check">
        {label}
      </Button>
    </div>
  );
}

export { MessageComposer };
