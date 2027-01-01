import { useState } from "react";
import { api } from "../api.js";
import { Error, nice, useAction, useLoad } from "../ui.jsx";

function Item({ item, reload }) {
  const [note, setNote] = useState("");
  const { busy, error, run } = useAction();
  const send = (status) => run(async () => {
    await api(`/applications/${item.id}/update`, { status, note });
    setNote(""); reload();
  });
  return (
    <article className="card">
      <div className="row">
        <div><h3>{item.title}</h3><p className="muted">{item.origin} · with {item.counterpart}{item.contact && ` · ${item.contact}`}</p></div>
        <span className={`tag status-${item.status}`}>{nice(item.status)}</span>
      </div>
      <ol className="timeline">{item.events.map((e, i) => (
        <li key={i}><b>{nice(e.status)}</b> <span className="muted">{e.actor} · {e.created_at.slice(0, 16)} UTC</span>{e.note && <div>{e.note}</div>}</li>
      ))}</ol>
      <textarea rows={2} aria-label="Message" placeholder="Add a message (optional with a status change)" value={note} onChange={(e) => setNote(e.target.value)} />
      <div className="actions">
        {item.next.map((s) => <button key={s} disabled={busy} onClick={() => send(s)}>Mark {nice(s)}</button>)}
        <button className="ghost" disabled={busy || !note.trim()} onClick={() => send(null)}>Send message</button>
      </div>
      <Error text={error} />
    </article>
  );
}

export default function Engagements() {
  const { data, error, reload } = useLoad(() => api("/applications"));
  return (
    <>
      <h2>Engagements</h2>
      <Error text={error} />
      {data?.length === 0 && <p className="muted">No applications or invitations yet.</p>}
      {data?.map((item) => <Item key={item.id} item={item} reload={reload} />)}
    </>
  );
}
