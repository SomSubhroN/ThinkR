import { useState } from "react";
import { api } from "../api.js";
import { Error, useAction } from "../ui.jsx";
import OpportunityForm from "./OpportunityForm.jsx";

const SAMPLE = "Our client Zenith Motors keeps rejecting fabric rolls and our rejection rate is around 9%. We check by eye today and miss small holes. We have some camera images from the line and want something that flags faults. Mail ravi@northwind.example for questions.";

const List = ({ title, items, empty = "None identified" }) => (
  <><h4>{title}</h4>{items.length ? <ul>{items.map((x, i) => <li key={i}>{x}</li>)}</ul> : <p className="muted">{empty}</p>}</>
);

const asListing = (d) => ({
  title: d.title.slice(0, 160),
  description: [d.background, "Objectives:\n" + d.objectives.map((x) => "• " + x).join("\n"),
    "Expected deliverables:\n" + d.deliverables.map((x) => "• " + x).join("\n"),
    "Expertise required: " + d.expertise.join(", ")].join("\n\n"),
  required_skills: d.skills.join(", "),
});

export default function Proposal() {
  const [text, setText] = useState("");
  const [draft, setDraft] = useState(null);
  const [publishing, setPublishing] = useState(false);
  const [published, setPublished] = useState(false);
  const { busy, error, run } = useAction();

  return (
    <>
      <h2>Proposal drafter</h2>
      <p className="muted">Describe your problem in your own words. A hosted AI model may process it. Emails, phone numbers and figures that match our checks are masked first, but names can slip through, so use fictional details.</p>
      <form className="card" onSubmit={(e) => {
        e.preventDefault();
        run(async () => { setPublishing(false); setPublished(false); setDraft(await api("/proposals", { text })); });
      }}>
        <textarea required minLength={30} rows={7} value={text} onChange={(e) => setText(e.target.value)} placeholder="What is going wrong? What do you have? What would success look like?" />
        <div className="actions">
          <button disabled={busy}>{busy ? "Drafting… (this can take a minute)" : "Draft proposal"}</button>
          <button type="button" className="ghost" onClick={() => setText(SAMPLE)}>Use sample</button>
        </div>
        <Error text={error} />
      </form>
      {draft && (<>
        <div className="two">
          <div className="card warn">
            <List title="Appears confidential (masked in the draft)" items={draft.confidential.map((c) => `${c.quote} — ${c.reason}`)} empty="Nothing flagged. Still read it yourself." />
          </div>
          <div className="card">
            <List title="Missing details" items={[...draft.missing_details, ...draft.open_questions]} />
          </div>
        </div>
        <article className="card">
          <h3>{draft.title}</h3>
          <p>{draft.background}</p>
          <List title="Objectives" items={draft.objectives} />
          <List title="Expected deliverables" items={draft.deliverables} />
          <List title="Expertise required" items={draft.expertise} />
          <p className="muted">Drafted by: {draft.source}. Review before sharing; automatic checks can miss things.</p>
          {published ? <p className="ok">Published. See My listings.</p>
            : <button onClick={() => setPublishing(!publishing)}>{publishing ? "Cancel" : "Edit and publish"}</button>}
        </article>
        {publishing && !published && <OpportunityForm initial={asListing(draft)} onDone={() => { setPublished(true); setPublishing(false); }} />}
      </>)}
    </>
  );
}
