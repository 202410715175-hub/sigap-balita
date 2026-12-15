"use client";

/** Klien API tipis dengan penanganan token dan pesan error berbahasa Indonesia. */

export class ApiError extends Error {
  constructor(message, status, detail) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

function readSession() {
  try {
    const raw = window.sessionStorage.getItem("sigap.session");
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export async function api(path, { method = "GET", body, token, signal } = {}) {
  const authToken = token ?? readSession()?.access_token;
  const headers = { "Content-Type": "application/json" };
  if (authToken) headers.Authorization = `Bearer ${authToken}`;

  let response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new ApiError(
      "Tidak dapat menghubungi server. Periksa apakah backend sudah berjalan.",
      0,
      null,
    );
  }

  if (response.status === 204) return null;

  const text = await response.text();
  let payload = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = { detail: text };
    }
  }

  if (!response.ok) {
    const detail = payload?.detail;
    let message = "Terjadi kesalahan pada server.";
    if (typeof detail === "string") message = detail;
    else if (detail?.message) message = detail.message;
    else if (Array.isArray(detail) && detail.length) {
      message = detail.map((d) => d.msg || d.message).join("; ");
    } else if (response.status === 401) {
      message = "Sesi berakhir. Silakan masuk kembali.";
    } else if (response.status === 403) {
      message = "Peran Anda tidak berhak melakukan tindakan ini.";
    } else if (response.status === 429) {
      message = "Terlalu banyak permintaan. Coba lagi sebentar.";
    }
    throw new ApiError(message, response.status, detail);
  }

  return payload;
}

export const apiClient = {
  login: (username, password) =>
    api("/auth/login", { method: "POST", body: { username, password } }),
  me: () => api("/auth/me"),
  children: (query = "") => api(`/children${query}`),
  child: (id) => api(`/children/${id}`),
  createChild: (body) => api("/children", { method: "POST", body }),
  updateChild: (id, body) => api(`/children/${id}`, { method: "PATCH", body }),
  growth: (id) => api(`/children/${id}/growth`),
  assess: (body) => api("/assessments", { method: "POST", body }),
  assessment: (id) => api(`/assessments/${id}`),
  explain: (id) => api(`/assessments/${id}/explain`),
  override: (id, body) =>
    api(`/assessments/${id}/override`, { method: "POST", body }),
  assessmentsByChild: (id) => api(`/assessments/by-child/${id}`),
  recentAssessments: (limit = 8) =>
    api(`/assessments/recent?limit=${limit}`),
  rules: () => api("/rules"),
  updateRule: (id, body) => api(`/rules/${id}`, { method: "PUT", body }),
  approveRule: (id) => api(`/rules/${id}/approve`, { method: "POST" }),
  dashboard: (months = 12) => api(`/dashboard?months=${months}`),
  dashboardExport: async (months = 12) => {
    const authToken = readSession()?.access_token;
    const response = await fetch(
      `/api/v1/dashboard/export?months=${months}`,
      {
        headers: authToken ? { Authorization: `Bearer ${authToken}` } : {},
      },
    );
    if (!response.ok) {
      throw new ApiError("Gagal mengunduh CSV dashboard.", response.status, null);
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `sigap-dashboard-${months}bln.csv`;
    anchor.click();
    URL.revokeObjectURL(url);
  },
  audit: (query = "") => api(`/audit${query}`),
  health: () => api("/health"),
};
