import { useChoiceLimit } from "../context/useChoiceLimit.js";
import { guidance } from "../data/guidance.js";
import * as React from "react";
import { useNavigate } from "react-router";
import { useCommunication } from "../context/useCommunication.js";
import { useMessageReview } from "../context/useMessageReview.js";
import { needs } from "../data/communication.js";
import { ProgressIndicator } from "../components/common/Feedback.jsx";
import { GuidanceBubble } from "../components/common/ShamsMascot.jsx";
import { SingleSwitchScanner } from "../components/accessibility/SingleSwitchScanner.jsx";
import { ChoiceCard } from "../components/communication/ChoiceCard.jsx";
import { Button } from "../components/common/Buttons.jsx";
import { MessageComposer } from "../components/communication/MessageComposer.jsx";

function Needs() {
  const { openReview, restoredDraft } = useMessageReview();
  const restored = restoredDraft?.restoreDetails;
  const { prefs } = useCommunication(),
    o = useNavigate(),
    [h, m] = React.useState(restored?.category ?? "الكل"),
    [v, p] = React.useState(restored?.category ? restoredDraft.items : []),
    [requestedPage, S] = React.useState(restored?.page ?? 0),
    [E, y] = React.useState(0),
    N = h === "الكل" ? needs : needs.filter((G) => G.category === h),
    L = useChoiceLimit(prefs),
    V = Math.ceil(N.length / L),
    x = Math.min(requestedPage, Math.max(0, V - 1)),
    U = N.slice(x * L, (x + 1) * L);
  function O(G) {
    (p((P) =>
      P.some((ee) => ee.id === G.id)
        ? P.filter((ee) => ee.id !== G.id)
        : [...P, G],
    ),
      y((P) => P + 1));
  }
  function Y() {
    if (!v.length) return;
    openReview({
      type: "request",
      items: v,
      text: v.map((G) => G.request).join("، و"),
      urgent: v.some((G) => G.urgent),
      restoreDetails: { category: h, page: x },
    });
  }
  return (
    <>
      <ProgressIndicator current={1} total={3} label="خَلِّينا نِجَهِّز رِسالْتَك" />
      <GuidanceBubble
        mood={v.length ? "help" : "listen"}
        revision={E}
        {...(v.length ? guidance.more : guidance.needs)}
      />
      <div className="category-bar">
        {["الكل", "أساسي", "أعراض", "تواصل", "راحة"].map((G) => (
          <button
            className={"filter-chip " + (h === G ? "active" : "")}
            onClick={() => {
              (m(G), S(0));
            }}
            key={G}
          >
            {{ الكل: "الكُلّ", أساسي: "أَساسِيّ", أعراض: "أَعْراض", تواصل: "تَواصُل", راحة: "راحَة" }[G]}
          </button>
        ))}
      </div>
      {prefs.single ? (
        <SingleSwitchScanner
          items={[
            ...(v.length
              ? [
                  {
                    id: "__review",
                    label: "راجِع رِسالْتِي",
                    icon: "Check",
                  },
                ]
              : []),
            ...N,
            {
              id: "__home",
              label: "الرَّئِيسِيَّة",
              icon: "House",
            },
          ]}
          onSelect={(G) =>
            G.id === "__review"
              ? Y()
              : G.id === "__home"
                ? o("/patient/home")
                : O(G)
          }
        />
      ) : (
        <div className="choice-grid">
          {U.map((G) => (
            <ChoiceCard
              item={G}
              selected={v.some((P) => P.id === G.id)}
              onSelect={() => O(G)}
              key={G.id}
            />
          ))}
        </div>
      )}
      {!prefs.single && V > 1 && (
        <div className="pagination">
          <Button
            icon="ChevronRight"
            kind="secondary"
            disabled={!x}
            onClick={() => S(x - 1)}
          >
            {"السّابِق"}
          </Button>
          <span>
            {x + 1}
            {" مِن "}
            {V}
          </span>
          <Button
            icon="ChevronLeft"
            kind="secondary"
            disabled={x + 1 >= V}
            onClick={() => S(x + 1)}
          >
            {"التّالِي"}
          </Button>
        </div>
      )}
      <MessageComposer items={v} remove={O} action={Y} label="راجِع رِسالْتِي" />
    </>
  );
}

export { Needs };
