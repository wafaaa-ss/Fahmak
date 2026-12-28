import * as React from "react";
import { useCommunication } from "../context/useCommunication.js";
import { PageHeading, Panel } from "../components/common/Feedback.jsx";
import { Icon } from "../components/ui/Icon.jsx";
import { HistoryEntries } from "../layouts/PatientLayout.jsx";
function History() {
  const { history } = useCommunication(),
    [kind, setKind] = React.useState("all"),
    [search, setSearch] = React.useState("");
  let filtered = history.filter((x) => {
    var S;
    return (
      (kind === "all" || x.kind === kind) &&
      (!search ||
        x.text.includes(search) ||
        ((S = x.question) == null ? void 0 : S.includes(search)))
    );
  });
  return (
    <>
      <PageHeading title="سِجِلّ التَّواصُل" sub="الرَّسائِل وَالإِجابات المُؤَكَّدَة فَقَط." />
      <div className="history-filters">
        <label className="search">
          <Icon name="Search" size={21} />
          <input
            value={search}
            onChange={(x) => setSearch(x.target.value)}
            placeholder="ابحث في السجل"
            aria-label="ابحث في السجل"
          />
        </label>
        <select
          aria-label="نوع الرسالة"
          value={kind}
          onChange={(x) => setKind(x.target.value)}
        >
          <option value="all">{"كل التواصل"}</option>
          <option value="request">{"طلبات"}</option>
          <option value="question">{"إجابات"}</option>
        </select>
      </div>
      <Panel>
        <HistoryEntries records={filtered} />
      </Panel>
    </>
  );
}
export { History };
