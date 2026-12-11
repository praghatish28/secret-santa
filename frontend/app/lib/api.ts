export const API = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000/api/v1";

export async function api<T = unknown>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    ...init,
    credentials: "include",
    headers: { "Content-Type": "application/json", ...(init.headers || {}) },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    // FastAPI validation errors (422) come back as a list of {msg, loc}; show the first one readably.
    const detail = Array.isArray(body.detail)
      ? String(body.detail[0]?.msg || "Please check the form").replace(/^Value error, /, "")
      : body.detail;
    throw new Error(detail || `Request failed (${response.status})`);
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}
