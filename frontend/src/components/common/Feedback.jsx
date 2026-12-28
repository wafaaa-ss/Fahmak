import * as React from "react";
import { useNavigate } from "react-router";
import { Icon } from "../ui/Icon.jsx";
import { statusLabels } from "../../data/communication.js";

function ProgressIndicator({ current, total, label }) {
  return (
    <div className="progress-wrap">
      <div className="progress-info">
        <span>{label}</span>
        <span>
          {current}
          {" مِن "}
          {total}
        </span>
      </div>
      <div
        className="progress"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={current}
        aria-label={label}
      >
        <div
          style={{
            width: Math.max(0, Math.min(100, (100 * current) / total)) + "%",
          }}
        />
      </div>
    </div>
  );
}

function PageHeading({ title, sub, action, back, small = !1 }) {
  let m = useNavigate();
  return (
    <div className={"page-head " + (small ? "small-head" : "")}>
      {back && (
        <button
          className="back"
          onClick={() => m(typeof back == "string" ? back : -1)}
        >
          <Icon name="ChevronRight" size={20} />
          {" رُجُوع"}
        </button>
      )}
      <div className="head-row">
        <div>
          <h1>{title}</h1>
          {sub && <p>{sub}</p>}
        </div>
        {action}
      </div>
    </div>
  );
}

function StatusBadge({ value, urgent = !1 }) {
  return (
    <span className={"status status-" + value + (urgent ? " important" : "")}>
      {urgent && <Icon name="AlertTriangle" size={15} />}
      <span>
        {urgent ? "مُهِمّ · " : ""}
        {statusLabels[value] || value}
      </span>
    </span>
  );
}

function EmptyState({
  icon = "Inbox",
  title = "لِسَّا مَا فِي مَعْلُومات",
  sub,
  children,
}) {
  return (
    <div className="empty">
      <div className="empty-icon">
        <Icon name={icon} size={34} />
      </div>
      <h3>{title}</h3>
      {sub && <p>{sub}</p>}
      {children}
    </div>
  );
}

function Panel({ children, className = "", ...o }) {
  return (
    <section className={"panel " + className} {...o}>
      {children}
    </section>
  );
}

function Dialog({ title, children, onClose }) {
  const dialog = React.useRef(null);
  const dismiss = React.useEffectEvent(onClose);
  React.useEffect(() => {
    const previousFocus = document.activeElement;
    dialog.current?.focus();
    function handleKeys(event) {
      if (event.key === "Escape") {
        event.preventDefault();
        dismiss();
      }
      if (event.key !== "Tab") return;
      const controls = dialog.current?.querySelectorAll(
        'button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex="0"]',
      );
      if (!controls?.length) return;
      const first = controls[0];
      const last = controls[controls.length - 1];
      if (
        event.shiftKey &&
        [first, dialog.current].includes(document.activeElement)
      ) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
    document.addEventListener("keydown", handleKeys);
    return () => {
      document.removeEventListener("keydown", handleKeys);
      if (previousFocus?.isConnected) previousFocus.focus();
    };
  }, []);
  return (
    <div
      className="modal-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div
        className="modal"
        ref={dialog}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-label={title}
      >
        <div className="head-row">
          <h2>{title}</h2>
          <button
            className="icon-btn"
            type="button"
            aria-label="إِغْلاق"
            onClick={onClose}
          >
            <Icon name="X" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

export {
  ProgressIndicator,
  PageHeading,
  StatusBadge,
  EmptyState,
  Panel,
  Dialog,
};
