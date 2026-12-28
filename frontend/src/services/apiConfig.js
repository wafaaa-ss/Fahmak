// Only the Vite development server may contact the local backend.
// Ignore stale external or loopback overrides in deployed builds.
const origin = import.meta.env?.DEV ? "http://127.0.0.1:8001" : "";
export const apiBase = origin + "/api/v1";
export const healthUrl = origin + "/health";
