import { useEffect, useState } from "react";
import { api, token } from "./api.js";
import Footer from "./Footer.jsx";
import Login from "./pages/Login.jsx";
import Discover from "./pages/Discover.jsx";
import Posted from "./pages/Posted.jsx";
import Proposal from "./pages/Proposal.jsx";
import Engagements from "./pages/Engagements.jsx";
import Profile from "./pages/Profile.jsx";

const PAGES = {
  discover: ["Discover", Discover, ["student", "faculty", "company"]],
  posted: ["My listings", Posted, ["faculty", "company"]],
  proposal: ["Proposal drafter", Proposal, ["company"]],
  engagements: ["Engagements", Engagements, ["student", "faculty", "company"]],
  profile: ["Profile", Profile, ["student", "faculty", "company"]],
};

export default function App() {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);
  const [page, setPage] = useState(location.hash.slice(1) || "discover");
  const [llm, setLlm] = useState(null);

  const loadUser = () => api("/me").then(setUser).catch(() => token.set(null)).finally(() => setReady(true));

  useEffect(() => {
    token.get() ? loadUser() : setReady(true);
    api("/health").then((h) => setLlm(h.llm)).catch(() => {});
    const onHash = () => setPage(location.hash.slice(1) || "discover");
    addEventListener("hashchange", onHash);
    return () => removeEventListener("hashchange", onHash);
  }, []);

  if (!ready) return null;
  if (!user) return <Login onDone={loadUser} />;

  const allowed = Object.entries(PAGES).filter(([, p]) => p[2].includes(user.role));
  const [key, [, Page]] = allowed.find(([k]) => k === page) || allowed[0];
  const aiReady = llm?.chat_ready && llm?.embed_ready;

  return (
    <>
      <header>
        <a className="brand" href="#discover">ThinkR</a>
        <nav>{allowed.map(([k, [label]]) => (
          <a key={k} href={`#${k}`} className={k === key ? "active" : ""}>{label}</a>
        ))}</nav>
        <div className="who">
          <span className={`ai ${aiReady ? "on" : ""}`} title={llm ? `${llm.chat_model} + ${llm.embed_model}` : ""}>
            {aiReady ? "AI on" : "AI off: using rules"}
          </span>
          <span>{user.name} · {user.role}</span>
          <button className="link" onClick={() => { token.set(null); setUser(null); location.hash = ""; }}>Sign out</button>
        </div>
      </header>
      <main><Page user={user} onUser={setUser} /></main>
      <Footer />
    </>
  );
}
