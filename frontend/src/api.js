const store = {
  get: () => { try { return sessionStorage.getItem("token"); } catch { return null; } },
  set: (t) => { try { t ? sessionStorage.setItem("token", t) : sessionStorage.removeItem("token"); } catch {} },
};
export const token = store;

export async function api(path, body, method) {
  const response = await fetch("/api" + path, {
    method: method || (body ? "POST" : "GET"),
    headers: {
      "Content-Type": "application/json",
      ...(store.get() ? { Authorization: `Bearer ${store.get()}` } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map((d) => `${d.loc?.at(-1)}: ${d.msg}`).join("; ")
      : data.detail;
    throw new Error(detail || `Request failed (${response.status})`);
  }
  return data;
}
