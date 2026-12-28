import * as React from "react";
import {
  useLocation,
  Outlet,
  Routes,
  Route,
  Navigate,
  HashRouter,
} from "react-router";
import { CommunicationProvider } from "./context/CommunicationProvider.jsx";
import { useCommunication } from "./context/useCommunication.js";
import { PatientLayout, Header } from "./layouts/PatientLayout.jsx";
import { Icon } from "./components/ui/Icon.jsx";
import { Welcome } from "./pages/Welcome.jsx";
import { Settings } from "./pages/Settings.jsx";
import {
  Assessment,
  Recommendation,
} from "./pages/Onboarding.jsx";
import { Home } from "./pages/Home.jsx";
import { Needs } from "./pages/Needs.jsx";
import { Pain } from "./pages/Pain.jsx";
import { Reviews } from "./pages/Reviews.jsx";
import { Ask } from "./pages/Ask.jsx";
import { Answer } from "./pages/Answer.jsx";
import {
  ConfirmationPanel,
  ConfirmationReceipt,
} from "./pages/Confirmation.jsx";
import { History } from "./pages/History.jsx";
function RouteEffects() {
  const location = useLocation();
  const { pathname } = location;
  const { stopAudio, clearAudioCache } = useCommunication();
  React.useEffect(() => {
    stopAudio();
    clearAudioCache();
  }, [location, stopAudio, clearAudioCache]);
  React.useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" });
    if (pathname !== "/") {
      document.getElementById("main-content")?.focus({ preventScroll: true });
    }
  }, [pathname]);
  return null;
}
function PatientRoutes() {
  return (
    <PatientLayout>
      <Outlet />
    </PatientLayout>
  );
}
function AppRoutes() {
  const { notice, setNotice, online } = useCommunication();
  return (
    <>
      <RouteEffects />
      <a
        className="skip-link"
        href="#main-content"
        onClick={(event) => {
          event.preventDefault();
          document.getElementById("main-content")?.focus();
        }}
      >
        {"تَخَطِّي إِلى المُحْتَوى"}
      </a>
      {!online && (
        <div className="offline-alert">
          <Icon name="WifiOff" size={18} />
          {" مَا فِي اتِّصال. فِيك تِسْتَخْدِم الصُّوَر لِلتَّواصُل."}
        </div>
      )}
      <Routes>
        <Route path="/" element={<Welcome />} />
        <Route path="/staff/reviews" element={<Reviews />} />
        <Route path="/login" element={<Welcome />} />
        <Route
          path="/accessibility"
          element={
            <>
              <Header />
              <main
                className="standalone-settings"
                id="main-content"
                tabIndex={-1}
              >
                <Settings standalone={!0} />
              </main>
            </>
          }
        />
        <Route path="/patient/onboarding" element={<Navigate to="/patient/home" replace />} />
        <Route path="/patient/assessment" element={<Assessment />} />
        <Route path="/patient/recommendation" element={<Recommendation />} />
        <Route element={<PatientRoutes />}>
          <Route path="/patient/home" element={<Home />} />
          <Route path="/patient/needs" element={<Needs />} />
          <Route path="/patient/pain" element={<Pain />} />
          <Route path="/patient/ask" element={<Ask />} />
          <Route path="/patient/question" element={<Answer />} />
          <Route path="/patient/confirm" element={<ConfirmationPanel />} />
          <Route path="/patient/confirmed" element={<ConfirmationReceipt />} />
          <Route path="/patient/history" element={<History />} />
          <Route path="/patient/settings" element={<Settings />} />
        </Route>
        <Route
          path="/staff/*"
          element={<Navigate to="/patient/home" replace={!0} />}
        />
        <Route path="*" element={<Navigate to="/" replace={!0} />} />
      </Routes>
      {notice && (
        <div className="toast" role="status">
          <Icon name="Info" size={23} />
          <span>{notice}</span>
          <button onClick={() => setNotice("")} aria-label="إغلاق الرسالة">
            <Icon name="X" size={19} />
          </button>
        </div>
      )}
    </>
  );
}
function App() {
  return (
    <CommunicationProvider>
      <HashRouter>
        <AppRoutes />
      </HashRouter>
    </CommunicationProvider>
  );
}
export default App;
