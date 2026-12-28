import { useSyncExternalStore } from "react";

const compact = window.matchMedia("(max-width: 600px) and (max-height: 760px)");
const phone = window.matchMedia("(max-width: 600px)");
function subscribe(refresh) {
  for (const query of [compact, phone]) query.addEventListener("change", refresh);
  return () => {
    for (const query of [compact, phone]) query.removeEventListener("change", refresh);
  };
}

export function useChoiceLimit(prefs) {
  const capacity = useSyncExternalStore(subscribe, () =>
    compact.matches ? 2 : phone.matches ? 4 : 8,
  );
  return Math.min(capacity, prefs.count, prefs.large ? 4 : 8);
}
