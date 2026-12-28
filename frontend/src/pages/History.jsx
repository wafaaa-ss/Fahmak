import * as React from "react";
import { useCommunication } from "../context/useCommunication.js";
import { PageHeading, Panel } from "../components/common/Feedback.jsx";
import { Icon } from "../components/ui/Icon.jsx";
import { HistoryEntries } from "../layouts/PatientLayout.jsx";
import { normalizeArabic } from "../data/communication.js";
function History() {
  const { history } = useCommunication(),
    [kind, setKind] = React.useState("all"),
    [search, setSearch] = React.useState("");
  const query = normalizeArabic(search.trim());
  const filtered = history.filter(
    ({ kind: entryKind, text, question }) =>
      (kind === "all" || entryKind === kind) &&
      (!query ||
        normalizeArabic(text).includes(query) ||
        (question && normalizeArabic(question).includes(query))),
  );
  return (
    <>
      <PageHeading title="سِجِلّ التَّواصُل" sub="الرَّسائِل وَالإِجابات المُؤَكَّدَة فَقَط." />
      <div className="history-filters">
        <label className="search">
          <Icon name="Search" size={21} />
          <input
            value={search}
            onChange={(x) => setSearch(x.target.value)}
            placeholder="اِبْحَث فِي السِّجِلّ"
            aria-label="اِبْحَث فِي السِّجِلّ"
          />
        </label>
        <select
          aria-label="نَوْع الرِّسَالَة"
          value={kind}
          onChange={(x) => setKind(x.target.value)}
        >
          <option value="all">{"كُلّ التَّوَاصُل"}</option>
          <option value="request">{"طَلَبات"}</option>
          <option value="question">{"إِجابات"}</option>
        </select>
      </div>
      <Panel>
        <HistoryEntries records={filtered} />
      </Panel>
    </>
  );
}
export { History };
