import { Icon } from "../ui/Icon.jsx";

function PreferenceToggle({ label, desc, value, onChange, icon }) {
  return (
    <label className="setting-row">
      <div className="setting-icon">{icon && <Icon name={icon} />}</div>
      <div className="setting-label">
        <strong>{label}</strong>
        {desc && <small>{desc}</small>}
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={value}
        aria-label={label}
        className={"toggle " + (value ? "on" : "")}
        onClick={onChange}
      >
        <span />
      </button>
    </label>
  );
}

function PreferenceField({ label, desc, icon, children }) {
  return (
    <div className="setting-row">
      <div className="setting-icon">
        <Icon name={icon} />
      </div>
      <div className="setting-label">
        <strong>{label}</strong>
        {desc && <small>{desc}</small>}
      </div>
      {children}
    </div>
  );
}

function AccessibilitySettings({ prefs, onChange }) {
  const o = (r, h) =>
    onChange({
      ...prefs,
      [r]: h,
    });
  return (
    <div className="settings-fields">
      <h3>{"العرض"}</h3>
      <PreferenceToggle
        label="الصور والرموز"
        desc="عرض صور تساعد على التعرّف على الخيارات"
        icon="Image"
        value={prefs.pics}
        onChange={() => o("pics", !prefs.pics)}
      />
      <PreferenceToggle
        label="تَبايُن عالٍ (داكِن)"
        desc="الوَضْع الفاتِح هُوَ الافْتِراضِيّ"
        icon="Contrast"
        value={prefs.high}
        onChange={() => o("high", !prefs.high)}
      />
      <PreferenceField label="حجم الخط" icon="Type">
        <select
          aria-label="حجم الخط"
          value={prefs.font}
          onChange={(r) => o("font", +r.target.value)}
        >
          <option value={1}>{"عادي"}</option>
          <option value={1.15}>{"كبير"}</option>
          <option value={1.3}>{"كبير جداً"}</option>
        </select>
      </PreferenceField>
      <PreferenceToggle
        label="عناصر كبيرة"
        icon="Maximize2"
        value={prefs.large}
        onChange={() => o("large", !prefs.large)}
      />
      <PreferenceToggle
        label="مسافات أكبر"
        icon="Move"
        value={prefs.spacing}
        onChange={() => o("spacing", !prefs.spacing)}
      />
      <PreferenceToggle
        label="تقليل الحركة"
        icon="Accessibility"
        value={prefs.reduced}
        onChange={() => o("reduced", !prefs.reduced)}
      />
      <PreferenceToggle
        label="إظهار شَمْس"
        icon="Bird"
        value={prefs.mascot}
        onChange={() => o("mascot", !prefs.mascot)}
      />
      <h3>{"الصوت والتحكّم"}</h3>
      <PreferenceToggle
        label="قِراءَة تَرْحِيب شَمْس تِلْقائِيًّا"
        desc="فِي شاشَة التَّرْحِيب فَقَط. فِي باقِي الشّاشات، اضْغَط زِرّ السَّمّاعَة."
        icon="Volume2"
        value={prefs.introNarration !== !1}
        onChange={() => o("introNarration", prefs.introNarration === !1)}
      />
      <PreferenceField label="سرعة القراءة" icon="Gauge">
        <select
          aria-label="سرعة القراءة"
          value={prefs.rate}
          onChange={(r) => o("rate", +r.target.value)}
        >
          <option value={0.7}>{"بطيئة"}</option>
          <option value={0.9}>{"طبيعية"}</option>
          <option value={1.1}>{"سريعة"}</option>
        </select>
      </PreferenceField>
      <PreferenceToggle
        label="الاختيار بزر واحد"
        desc="عرض الخيارات بالتتابع"
        icon="CircleDot"
        value={prefs.single}
        onChange={() => o("single", !prefs.single)}
      />
      <PreferenceField label="سرعة المسح" icon="Timer">
        <select
          aria-label="سرعة المسح"
          value={prefs.scanSpeed}
          onChange={(r) => o("scanSpeed", +r.target.value)}
        >
          {[2, 3, 4, 6, 8].map((r) => (
            <option value={r} key={r}>
              {r}
              {" ثوانٍ"}
            </option>
          ))}
        </select>
      </PreferenceField>
      <PreferenceField label="عدد الخيارات الظاهرة" icon="LayoutGrid">
        <select
          aria-label="عدد الخيارات الظاهرة"
          value={prefs.count}
          onChange={(r) => o("count", +r.target.value)}
        >
          {[2, 4, 6, 8].map((r) => (
            <option value={r} key={r}>
              {r}
            </option>
          ))}
        </select>
      </PreferenceField>
    </div>
  );
}

export { AccessibilitySettings };
