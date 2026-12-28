import { nowIso } from "../data/communication.js";

// Confirmed communication stays in memory for this tab's session.
const records = new Map();
export const localHistory = {
  list: () => [...records.values()].reverse(),
  async confirm(message) {
    if (!records.has(message.id)) {
      records.set(message.id, {
        ...message,
        status: "confirmed",
        createdAt: nowIso(),
      });
    }
    return records.get(message.id);
  },
};

// The repository has no callable backend contract yet. Keep the transport
// available to a future contract adapter without guessing endpoint paths.
export const configuredBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim();

export async function requestJson(path, options, baseUrl = configuredBaseUrl) {
  if (!baseUrl) throw new Error("backend-unconfigured");
  const response = await fetch(
    baseUrl.replace(/\/$/, "") + "/" + path.replace(/^\//, ""),
    options,
  );
  if (!response.ok) throw new Error("backend-request-failed");
  try {
    return await response.json();
  } catch {
    throw new Error("invalid-backend-response");
  }
}
