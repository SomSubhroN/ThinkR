import { useState } from "react";
import { api } from "../api.js";
import { Error, Skills, useAction, useLoad } from "../ui.jsx";
import Explanation from "./Explanation.jsx";

function Card({ item, user }) {
  const [note, setNote] = useState("");
  const [applying, setApplying] = useState(false);
  const [sent, setSent] = useState(false);
  const { busy, error, run } = useAction();
  const match = item.match;
  const open = user.role === "company" ? ["company"] : ["any", user.role];
  const canApply = item.owner_id !== user.id && open.includes(item.audience);

  return (
    <article className="card">
      <div className="row">
        <div>
          <span className="tag">{item.kind}</span>
          <h3>{item.title}</h3>
          <p className="muted">{[item.posted_by, item.location, item.compensation, item.deadline && `Apply by ${item.deadline}`].filter(Boolean).join(" · ")}</p>
        </div>
        {match && <div className="score" style={{ "--p": match.score }}><b>{match.score}</b><small>match</small></div>}
      </div>
      <p>{item.description}</p>
      {match ? (<>
        {match.matched.length > 0 && <p>You have <Skills items={match.matched} tone="good" /></p>}
        {match.missing.length + match.missing_preferred.length > 0 &&
          <p>To build <Skills items={[...match.missing, ...match.missing_preferred]} tone="gap" /></p>}
      </>) : <p><Skills items={[...item.required_skills, ...item.preferred_skills]} /></p>}
      {canApply && (<>
        <div className="actions">
          {sent ? <span className="ok">Sent. Track it under Engagements.</span>
            : <button onClick={() => setApplying(!applying)}>{item.kind === "research" ? "Propose collaboration" : "Apply"}</button>}
          <Explanation oppId={item.id} />
        </div>
        {applying && !sent && (
          <form onSubmit={(e) => { e.preventDefault(); run(async () => { await api(`/opportunities/${item.id}/apply`, { note }); setSent(true); }); }}>
            <textarea rows={3} placeholder="Why are you interested? What would you contribute?" value={note} onChange={(e) => setNote(e.target.value)} />
            <button disabled={busy}>Send</button>
          </form>
        )}
        <Error text={error} />
      </>)}
    </article>
  );
}

export default function Discover({ user }) {
  const [tab, setTab] = useState("recommended");
  const [q, setQ] = useState("");
  const [kind, setKind] = useState("");
  const { data, error } = useLoad(
    () => tab === "recommended" ? api("/recommendations")
      : api(`/opportunities?q=${encodeURIComponent(q)}&kind=${kind}`).then((items) => ({ items })),
    [tab, q, kind]);

  return (
    <>
      <h2>Opportunities</h2>
      {user.role === "company" && (
        <div className="card">
          <b>What you can do</b>
          <p>Apply below to partnerships that faculty offer to companies, or:</p>
          <div className="actions">
            <a href="#posted">Post a listing and invite candidates</a>
            <a href="#proposal">Draft a proposal from a problem</a>
          </div>
        </div>
      )}
      <div className="tabs">
        <button className={tab === "recommended" ? "" : "ghost"} onClick={() => setTab("recommended")}>Recommended for you</button>
        <button className={tab === "all" ? "" : "ghost"} onClick={() => setTab("all")}>Browse all</button>
      </div>
      {tab === "all" && (
        <div className="filters">
          <input aria-label="Search" placeholder="Search skills, titles, organisations" value={q} onChange={(e) => setQ(e.target.value)} />
          <select aria-label="Type" value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="">All types</option><option value="internship">Internships</option><option value="project">Projects</option>
            <option value="research">Research</option><option value="training">Skill development</option>
          </select>
        </div>
      )}
      <Error text={error} />
      {!data ? <p className="muted">Loading…</p> : (<>
        {tab === "recommended" && data.method && <p className="muted">
          Ranked by skill overlap and {data.method === "embeddings" ? "AI semantic similarity" : "keyword similarity (AI unavailable)"}.
          {!user.skills.length && " Add skills on your profile to get better matches."}
        </p>}
        {data.items.length === 0 && <p className="muted">Nothing matches yet.</p>}
        <div className="grid">{data.items.map((item) => <Card key={item.id} item={item} user={user} />)}</div>
      </>)}
    </>
  );
}
