# Fahmak frontend

## Run locally

From the repository root on Windows:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
npm.cmd run lint
npm.cmd run build
```

The application opens in Arabic, with one shared communication experience. It matches the published Fahmak Version 11 layout and uses local copies of its Shams artwork, pictograms and Cairo font. Hash routes let Vite serve the application without server-side route rewrites.

## Local integration

Run the backend using [the backend setup](../backend/README.md) on 127.0.0.1:8001.
Open http://127.0.0.1:5173/#/patient/ask. Use the same IP for both services.
The client defaults to http://127.0.0.1:8001/api/v1 and sends credentials with all requests.
Never put server credentials in frontend environment variables.

Enter text, allow microphone access, or upload a browser-decodable recording of at most 30 seconds and 10 MB. Audio is converted locally to mono PCM16 WAV at 16 kHz. Allow up to ten minutes for CPU transcription. Check the original and proposed text before submitting. Transcription drafts expire after five minutes. A confirmed eligible question may trigger a paid call when enabled on the server. Cancelling the wait cannot recall a submitted request.

Keep the question tab open during review. The client polls the session-bound result, never resubmitting the question. Decisions expire after ten minutes. In a separate browser profile, staff can open http://127.0.0.1:5173/#/staff/reviews and enter their independent reviewer credential at runtime. Refresh the queue to see new drafts. Lock it after use. No reviewer credential belongs in the patient session. Review is for the complete set of options, never for selecting an answer.

No fallback answers are generated on errors. Patient selections and history stay in tab memory. Only accessibility preferences persist. Use synthetic content only.
