import { useState } from "react";
import { api } from "../api.js";
import { Error, Skills, useAction, useLoad } from "../ui.jsx";
import OpportunityForm from "./OpportunityForm.jsx";
import Explanation from "./Explanation.jsx";

function Candidates({ opp }) {
  const { data, error } = useLoad(() => api(`/opportunities/${opp.id}/candidates`), [opp.id]);
  const [invited, setInvited] = useState({});
  const action = useAction();
  if (!data) return error ? <Error text={error} /> : <p className="muted">Ranking candidates…</p>;
  return (
    <div className="candidates">
      {data.items.length === 0 && <p className="muted">No eligible profiles with skills yet.</p>}
      {data.items.map((c) => (
        <div key={c.id} className="candidate">
          <div className="row">
            <div><b>{c.name}</b> <span className="muted">{c.headline}</span></div>
            <b>{c.match.score}%</b>
          </div>
          <Skills items={c.match.matched} tone="good" /> <Skills items={c.match.missing} tone="gap" />
          <div className="actions">
            {invited[c.id] ? <span className="ok">Invited</span> : (
              <button disabled={action.busy} onClick={() => action.run(async () => {
                await api(`/opportunities/${opp.id}/invite`, { user_id: c.id, note: "We think you are a strong fit." });
                setInvited((v) => ({ ...v, [c.id]: true }));
              })}>Invite</button>
            )}
            <Explanation oppId={opp.id} userId={c.id} />
          </div>
        </div>
      ))}
      <Error text={action.error} />
    </div>
  );
}

export default function Posted() {
  const { data, error, reload } = useLoad(() => api("/my/opportunities"));
  const [creating, setCreating] = useState(false);
  const [openId, setOpenId] = useState(null);
  const action = useAction();
  return (
    <>
      <div className="row"><h2>My listings</h2><button onClick={() => setCreating(!creating)}>{creating ? "Cancel" : "New listing"}</button></div>
      {creating && <OpportunityForm onDone={() => { setCreating(false); reload(); }} />}
      <Error text={error || action.error} />
      {data?.length === 0 && !creating && <p className="muted">You have not posted anything yet.</p>}
      {data?.map((opp) => (
        <article key={opp.id} className="card">
          <div className="row">
            <div><span className="tag">{opp.kind}</span><h3>{opp.title}</h3></div>
            <span className="tag">{opp.status}</span>
          </div>
          <p><Skills items={[...opp.required_skills, ...opp.preferred_skills]} /></p>
          <div className="actions">
            <button onClick={() => setOpenId(openId === opp.id ? null : opp.id)}>{openId === opp.id ? "Hide matches" : "Find candidates"}</button>
            {opp.status === "open" && <button className="ghost" onClick={() => action.run(async () => { await api(`/opportunities/${opp.id}/close`, {}); reload(); })}>Close listing</button>}
          </div>
          {openId === opp.id && <Candidates opp={opp} />}
        </article>
      ))}
    </>
  );
}
