import { createContext, useContext } from "react";

export const CommunicationContext = createContext(null);

export function useCommunication() {
  const context = useContext(CommunicationContext);
  if (!context) throw new Error("CommunicationProvider is missing");
  return context;
}
