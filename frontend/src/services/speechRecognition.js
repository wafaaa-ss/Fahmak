export function createBrowserRecognition() {
  const Recognition =
    window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition) return null;
  const recognition = new Recognition();
  recognition.lang = "ar-PS";
  recognition.continuous = true;
  recognition.interimResults = true;
  return recognition;
}
