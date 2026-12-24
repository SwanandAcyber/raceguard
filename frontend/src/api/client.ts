const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

export function getToken(): string | null {
  return localStorage.getItem("raceguard_token");
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem("raceguard_token", token);
  else localStorage.removeItem("raceguard_token");
}

export async function apiRequest<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401 && path !== "/api/auth/login") {
    setToken(null);
    window.dispatchEvent(new Event("raceguard:unauthorized"));
  }

  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await res.json()
    : await res.text();

  if (!res.ok) {
    const msg =
      typeof data === "object" && data?.error
        ? data.error
        : `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return data as T;
}

export async function downloadPdf(reportType: string) {
  const token = getToken();
  const res = await fetch(`${API_BASE}/api/reports/pdf/${reportType}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) {
    throw new Error(`Failed to generate ${reportType} report`);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `raceguard_${reportType}_report.pdf`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
