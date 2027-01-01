import { useCallback, useEffect, useState } from "react";

// Load data for a page, with error state and a reload function.
export function useLoad(loader, deps = []) {
  const [state, setState] = useState({ data: null, error: "" });
  const reload = useCallback(() => {
    loader().then((data) => setState({ data, error: "" }))
      .catch((e) => setState({ data: null, error: e.message }));
  }, deps);
  useEffect(reload, [reload]);
  return { ...state, reload };
}

// Run a button action with a busy flag and visible error.
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = async (fn) => {
    setBusy(true); setError("");
    try { await fn(); } catch (e) { setError(e.message); } finally { setBusy(false); }
  };
  return { busy, error, run };
}

export const Error = ({ text }) => text ? <p className="error" role="alert">{text}</p> : null;
export const Skills = ({ items, tone = "" }) => (
  <span className="chips">{items.map((s) => <span key={s} className={`chip ${tone}`}>{s}</span>)}</span>
);
export const Field = ({ label, children }) => <label><span>{label}</span>{children}</label>;
export const splitSkills = (text) => text.split(",").map((s) => s.trim()).filter(Boolean);
export const nice = (status) => status.replace("_", " ");
