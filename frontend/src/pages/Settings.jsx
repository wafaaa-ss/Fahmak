import * as React from "react";
import { useNavigate } from "react-router";
import { useCommunication } from "../context/useCommunication.js";
import { PageHeading, Panel } from "../components/common/Feedback.jsx";
import { GuidanceBubble } from "../components/common/ShamsMascot.jsx";
import { AccessibilitySettings } from "../components/accessibility/Preferences.jsx";
import { ChoiceCard } from "../components/communication/ChoiceCard.jsx";
import { needsById, defaultPreferences } from "../data/communication.js";
import { AudioButton, Button } from "../components/common/Buttons.jsx";
function Settings({ standalone = !1 }) {
  const { prefs, setPrefs, patient, updatePatient, setNotice } =
      useCommunication(),
    navigate = useNavigate(),
    [preview, setPreview] = React.useState(prefs),
    applyPreferences = (y) => {
      (setPreview(y), setPrefs(y));
    };
  return (
    <>
      <PageHeading
        title="إِعْدادات المُساعَدَة"
        sub="فاهمك بيتكيّف معك، غيّر اللي بناسبك."
        back={standalone ? "/" : "/patient/home"}
      />
      <GuidanceBubble
        mood="help"
        text="خَلِّينا نِسَهِّل عَلَيْك التَّواصُل."
        sub="هُون بِتْقْدَر تْغَيِّر حَجْم الخَطّ، وَالصُّوَر، وَالصَّوْت، وَطَرِيقَة الاخْتِيار."
      />
      <div className="settings-layout">
        <Panel>
          <AccessibilitySettings prefs={preview} onChange={applyPreferences} />
        </Panel>
        <Panel className="settings-preview">
          <h3>{"معاينة"}</h3>
          <ChoiceCard
            item={needsById.water}
            selected={!0}
            onSelect={() => setNotice("اختيار تجريبي")}
          />
          <AudioButton text="بدي مي" compact={!1} />
          <div className="stack">
            <Button
              onClick={async () => {
                (updatePatient(patient.id, {
                  prefs: preview,
                }),
                  setPrefs(preview),
                  navigate(standalone ? "/" : "/patient/home"),
                  setNotice("تم حفظ الإعدادات"));
              }}
            >
              {"حِفْظ وَعَوْدَة"}
            </Button>
            <Button
              kind="secondary"
              onClick={() =>
                applyPreferences({
                  ...defaultPreferences,
                })
              }
            >
              {"إعادة الضبط"}
            </Button>
            <Button
              kind="quiet"
              onClick={() => navigate("/patient/assessment")}
            >
              {"إعادة تقييم القدرات"}
            </Button>
          </div>
        </Panel>
      </div>
    </>
  );
}
export { Settings };
