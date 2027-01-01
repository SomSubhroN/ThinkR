import { useState } from "react";
import { api, token } from "../api.js";
import { Error, Field, useAction } from "../ui.jsx";
import Footer from "../Footer.jsx";

const DEMOS = [["Student", "student@demo.in"], ["Faculty", "faculty@demo.in"], ["Company", "company@demo.in"]];

export default function Login({ onDone }) {
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ email: "", password: "", name: "", role: "student" });
  const { busy, error, run } = useAction();
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = (values) => run(async () => {
    const { token: t } = await api(`/auth/${mode}`, values);
    token.set(t);
    await onDone();
  });

  return (
    <main className="auth">
      <h1>ThinkR</h1>
      <p className="muted">Where real industry problems meet academic expertise.</p>
      <form className="card" onSubmit={(e) => { e.preventDefault(); submit(form); }}>
        {mode === "register" && (<>
          <Field label="Name"><input required value={form.name} onChange={set("name")} /></Field>
          <Field label="I am a">
            <select value={form.role} onChange={set("role")}>
              <option value="student">Student</option><option value="faculty">Faculty member</option><option value="company">Company</option>
            </select>
          </Field>
        </>)}
        <Field label="Email"><input type="email" required value={form.email} onChange={set("email")} /></Field>
        <Field label="Password"><input type="password" required minLength={8} value={form.password} onChange={set("password")} /></Field>
        <Error text={error} />
        <button disabled={busy}>{mode === "login" ? "Sign in" : "Create account"}</button>
        <button type="button" className="link" onClick={() => setMode(mode === "login" ? "register" : "login")}>
          {mode === "login" ? "New here? Create an account" : "Have an account? Sign in"}
        </button>
      </form>
      {mode === "login" && (
        <div className="demos">
          <span className="muted">Try a demo account:</span>
          {DEMOS.map(([label, email]) => (
            <button key={email} className="ghost" disabled={busy} onClick={() => submit({ email, password: "demo1234" })}>{label}</button>
          ))}
        </div>
      )}
      <p className="muted">Demo site: please use fictional information only.</p>
      <Footer />
    </main>
  );
}
