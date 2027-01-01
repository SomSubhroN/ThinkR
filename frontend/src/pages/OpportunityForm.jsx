import { useState } from "react";
import { api } from "../api.js";
import { Error, Field, splitSkills, useAction } from "../ui.jsx";

export default function OpportunityForm({ initial = {}, onDone }) {
  const [form, setForm] = useState({
    kind: "project", audience: "any", title: "", description: "", required_skills: "",
    preferred_skills: "", location: "", compensation: "", deadline: "", allow_sensitive: false, ...initial,
  });
  const { busy, error, run } = useAction();
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  return (
    <form className="card" onSubmit={(e) => {
      e.preventDefault();
      run(async () => {
        await api("/opportunities", { ...form, deadline: form.deadline || null,
          required_skills: splitSkills(form.required_skills), preferred_skills: splitSkills(form.preferred_skills) });
        onDone();
      });
    }}>
      <Field label="Title"><input required value={form.title} onChange={set("title")} /></Field>
      <Field label="Description"><textarea required rows={7} value={form.description} onChange={set("description")} /></Field>
      <div className="two">
        <Field label="Type"><select value={form.kind} onChange={set("kind")}>
          <option value="internship">Internship</option><option value="project">Industrial project</option>
          <option value="research">Sponsored research</option><option value="training">Skill development</option>
        </select></Field>
        <Field label="Open to"><select value={form.audience} onChange={set("audience")}>
          <option value="any">Students and faculty</option><option value="student">Students</option><option value="faculty">Faculty</option><option value="company">Companies</option>
        </select></Field>
        <Field label="Required skills (comma separated)"><input value={form.required_skills} onChange={set("required_skills")} /></Field>
        <Field label="Preferred skills"><input value={form.preferred_skills} onChange={set("preferred_skills")} /></Field>
        <Field label="Location"><input value={form.location} onChange={set("location")} /></Field>
        <Field label="Stipend or funding"><input value={form.compensation} onChange={set("compensation")} /></Field>
        <Field label="Deadline"><input type="date" value={form.deadline} onChange={set("deadline")} /></Field>
      </div>
      <Error text={error} />
      {error.startsWith("Possibly confidential") && (
        <label className="check"><input type="checkbox" checked={form.allow_sensitive} onChange={set("allow_sensitive")} /> I have reviewed these and want to publish anyway</label>
      )}
      <button disabled={busy}>Publish listing</button>
    </form>
  );
}
