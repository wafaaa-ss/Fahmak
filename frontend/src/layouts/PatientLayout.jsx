import shamsIcon from "../assets/shams-icon.png";
import { useNavigate, useLocation, Link } from "react-router";
import { useCommunication } from "../context/useCommunication.js";
import { useArabicPresentation } from "../context/useArabicPresentation.js";
import { Brand, AudioButton } from "../components/common/Buttons.jsx";
import { Icon } from "../components/ui/Icon.jsx";
import { formatDate } from "../data/communication.js";
import { StatusBadge, EmptyState } from "../components/common/Feedback.jsx";

function Header({ patient = false }) {
  const navigate = useNavigate();
  return (
    <header className="top-header">
      <div className="top-inner">
        <Brand />
        <div className="top-tools">
          <button
            type="button"
            className="header-action"
            aria-label="الإِعْدادات"
            onClick={() =>
              navigate(patient ? "/patient/settings" : "/accessibility")
            }
          >
            <Icon name="Settings" size={21} />
            <span>{"الإِعْدادات"}</span>
          </button>
        </div>
      </div>
    </header>
  );
}

function AboutShams({ mobile = !1 }) {
  const { prefs } = useCommunication();
  return (
    <section
      className={"shams-about" + (mobile ? " shams-about-mobile" : "")}
      aria-label="تَعَرَّف عَلى شَمْس"
    >
      {prefs.mascot && (
        <img className="shams-about-bird" src={shamsIcon} alt="" />
      )}
      <div>
        <h3>{"مِين شَمْس؟"}</h3>
        <p>
          {
            "أَنا شَمْس، صَدِيقْتَك فِي التَّواصُل. أَنا عُصْفُور الشَّمْس الفِلَسْطِينِيّ. بَساعِدَك تْعَبِّر عَن احْتِياجاتَك بِالطَّرِيقَة اللِّي بِتْرِيحَك."
          }
        </p>
      </div>
    </section>
  );
}

const navigationItems = [
  ["/patient/home", "House", "الرَّئِيسِيَّة"],
  ["/patient/needs", "LayoutGrid", "احْتِياجاتِي"],
  ["/patient/ask", "Mic", "سُؤال لِلْمَرِيض"],
  ["/patient/history", "History", "سِجِلّ التَّواصُل"],
];

function NavigationLinks({ showPending = false }) {
  const { pathname } = useLocation();
  const { active } = useCommunication();
  return navigationItems.map(([to, icon, label]) => {
    const selected =
      pathname === to ||
      (to === "/patient/ask" && pathname === "/patient/question");
    return (
      <Link
        to={to}
        key={to}
        className={selected ? "active" : ""}
        aria-current={selected ? "page" : undefined}
      >
        <Icon name={icon} />
        <span>{label}</span>
        {showPending &&
          to === "/patient/ask" &&
          active?.status === "awaiting" && <i className="nav-dot" />}
      </Link>
    );
  });
}

function Sidebar() {
  return (
    <aside className="patient-sidebar">
      <nav className="patient-nav" aria-label="التَّنَقُّل الرَّئِيسِيّ">
        <NavigationLinks showPending />
      </nav>
      <AboutShams />
    </aside>
  );
}

function BottomNavigation() {
  return (
    <nav className="patient-bottom" aria-label="التَّنَقُّل الرَّئِيسِيّ">
      <NavigationLinks />
    </nav>
  );
}

function PatientLayout({ children }) {
  const { pathname } = useLocation();
  const solo = [
    "/patient/confirm",
    "/patient/confirmed",
    "/patient/pain",
  ].includes(pathname);
  return (
    <>
      <Header patient />
      <div className="patient-layout">
        {!solo && <Sidebar />}
        <main
          className={solo ? "patient-main solo" : "patient-main"}
          id="main-content"
          tabIndex={-1}
        >
          {children}
        </main>
      </div>
      {!solo && <BottomNavigation />}
    </>
  );
}

function HistoryEntries({
  records,

  empty = "لِسَّا مَا فِي رَسايِل مُؤَكَّدَة",
}) {
  const present = useArabicPresentation(
    records.flatMap(({ question, text }) => [question, text]),
  );
  return records.length ? (
    <div className="history-list">
      {records.map((h) => {
        return (
          <article className="history-row" key={h.id}>
            <div className="record-icon">
              <Icon
                name={
                  h.urgent
                    ? "AlertTriangle"
                    : h.kind === "question"
                      ? "MessageCircle"
                      : "HandHelping"
                }
              />
            </div>
            <div className="record-main">
              {h.question && (
                <p className="sub">{present(h.question).displayText}</p>
              )}
              <h3>{present(h.text).displayText}</h3>
              <small>{formatDate(h.createdAt)}</small>
            </div>
            <StatusBadge value={h.status} urgent={h.urgent} />
            <AudioButton text={h.text} spoken={present(h.text)} />
          </article>
        );
      })}
    </div>
  ) : (
    <EmptyState icon="History" title={empty} sub="الرَّسايِل المُؤَكَّدَة بِتِظْهَر هُون." />
  );
}

export { Header, AboutShams, PatientLayout, HistoryEntries };
