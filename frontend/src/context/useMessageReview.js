import { useLocation, useNavigate } from "react-router";
import { makeId } from "../data/communication.js";
import { useCommunication } from "./useCommunication.js";

export function useMessageReview() {
  const { draft, setDraft } = useCommunication();
  const { key } = useLocation();
  const navigate = useNavigate();

  function openReview(message) {
    const id = makeId();
    setDraft({ ...message, id, originKey: key });
    navigate("/patient/confirm", { state: { draftId: id } });
  }

  // Use the original history entry to restore selections on either kind of Back.
  return { openReview, restoredDraft: draft?.originKey === key ? draft : null };
}
