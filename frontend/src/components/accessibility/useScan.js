import { useLocation } from "react-router";
import * as React from "react";
import { useCommunication } from "../../context/useCommunication.js";
// Item order is the same as the RTL reading order. Depend on scalar keys so
// provider updates (including audio progress) cannot restart a spoken label.
export function useScan(items, onSelect, present) {
  const { pathname } = useLocation();
  const { prefs, play, stopAudio, audio } = useCommunication();
  const [position, setPosition] = React.useState(0);
  const [paused, setPaused] = React.useState(false);
  const [cycle, restart] = React.useReducer((n) => n + 1, 0);
  const activeIndex = position % (items.length || 1);
  const currentItem = items[activeIndex];
  const id = currentItem?.id;
  const label = currentItem?.label;
  const size = items.length;
  const enabled = prefs.single && !!label && !paused;
  const audible = prefs.auditoryScan === true;
  const presentation = React.useEffectEvent(() => present?.(label));
  const busy = React.useEffectEvent(() => ["loading", "playing"].includes(audio.state));

  React.useEffect(() => {
    if (!enabled || window.location.hash.split("?")[0] !== "#" + pathname) return;
    let cancelled = false;
    let timer;
    let watchdog;
    function wait() {
      clearTimeout(watchdog);
      clearTimeout(timer);
      if (cancelled) return;
      timer = setTimeout(() => {
        if (document.hidden || busy()) return wait();
        setPosition((index) => (index + 1) % size);
      }, prefs.scanSpeed * 1000);
    }
    function speak() {
      if (document.hidden || busy()) return wait();
      watchdog = setTimeout(() => {
        stopAudio();
        wait();
      }, 30000);
      play(label, false, {
        spoken: presentation(),
        onEnd: wait,
        onInterrupt: wait,
        onError: wait,
      });
    }
    if (audible) timer = setTimeout(speak, 90);
    else wait();
    return () => {
      cancelled = true;
      clearTimeout(timer);
      clearTimeout(watchdog);
      stopAudio();
    };
  }, [pathname, enabled, audible, id, label, cycle, activeIndex, size, prefs.scanSpeed, play, stopAudio]);

  function selectCurrent() {
    if (!currentItem) return;
    stopAudio();
    onSelect(currentItem);
    setPosition(0);
    restart();
  }
  const select = React.useEffectEvent(selectCurrent);
  React.useEffect(() => {
    if (!prefs.single) return;
    function key(event) {
      if (event.code !== "Space" || event.defaultPrevented ||
          event.target.closest?.("input,textarea,select,a,[contenteditable=true],button:not(.scan-select)")) return;
      event.preventDefault();
      if (!event.repeat) select();
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [prefs.single]);

  return { activeIndex, currentItem, selectCurrent, paused, setPaused, setPosition, restart };
}
