import { useState } from "react";
import { api } from "../api.js";
import { Error, Field, splitSkills, useAction } from "../ui.jsx";

export default function Profile({ user, onUser }) {
  const [form, setForm] = useState({ ...user, skills: user.skills.join(", ") });
  const [saved, setSaved] = useState(false);
  const { busy, error, run } = useAction();
  const set = (k) => (e) => { setSaved(false); setForm({ ...form, [k]: e.target.value }); };
  const company = user.role === "company";
  return (
    <>
      <h2>{company ? "Organisation profile" : "Your profile"}</h2>
      <form className="card" onSubmit={(e) => {
        e.preventDefault();
        run(async () => {
          onUser(await api("/me", { name: form.name, organisation: form.organisation, headline: form.headline, bio: form.bio, skills: splitSkills(form.skills) }, "PUT"));
          setSaved(true);
        });
      }}>
        <Field label="Name"><input required value={form.name} onChange={set("name")} /></Field>
        <Field label={company ? "Company" : "Institution"}><input value={form.organisation} onChange={set("organisation")} /></Field>
        <Field label="Headline"><input value={form.headline} onChange={set("headline")} /></Field>
        <Field label={company ? "What you do and what you need" : "Experience and interests"}><textarea rows={5} value={form.bio} onChange={set("bio")} /></Field>
        <Field label={company ? "Capabilities (comma separated)" : "Skills (comma separated)"}><input value={form.skills} onChange={set("skills")} /></Field>
        <Error text={error} />
        <div className="actions"><button disabled={busy}>Save profile</button>{saved && <span className="ok">Saved</span>}</div>
      </form>
    </>
  );
}
