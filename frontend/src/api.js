const BASE_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

export function saveTokens(tokens) {
  sessionStorage.setItem("access", tokens.access);
  sessionStorage.setItem("refresh", tokens.refresh);
}

export function clearTokens() {
  sessionStorage.removeItem("access");
  sessionStorage.removeItem("refresh");
}

export function hasToken() {
  return Boolean(sessionStorage.getItem("access"));
}

function formatError(data) {
  if (typeof data === "string") return data;
  if (!data) return "Request failed.";

  if (data.detail) return String(data.detail);
  if (data.error) return String(data.error);

  return Object.entries(data)
    .map(([field, messages]) => {
      const message = Array.isArray(messages)
        ? messages.join(", ")
        : String(messages);

      return `${field}: ${message}`;
    })
    .join("; ");
}

async function parseResponse(response) {
  const text = await response.text();

  if (!text) return null;

  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

export async function api(
  path,
  { method = "GET", body, auth = true } = {}
) {
  const makeRequest = (accessToken) => {
    const headers = {
      "Content-Type": "application/json",
    };

    if (auth && accessToken) {
      headers.Authorization = `Bearer ${accessToken}`;
    }

    return fetch(`${BASE_URL}${path}`, {
      method,
      headers,
      body: body === undefined
        ? undefined
        : JSON.stringify(body),
    });
  };

  let response = await makeRequest(
    sessionStorage.getItem("access")
  );

  if (
    auth &&
    response.status === 401 &&
    sessionStorage.getItem("refresh")
  ) {
    try {
      const refreshResponse = await fetch(
        `${BASE_URL}/api/auth/token/refresh/`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            refresh: sessionStorage.getItem("refresh"),
          }),
        }
      );

      if (!refreshResponse.ok) {
        throw new Error("Session expired.");
      }

      const tokens = await refreshResponse.json();

      sessionStorage.setItem("access", tokens.access);

      response = await makeRequest(tokens.access);
    } catch {
      clearTokens();
      window.dispatchEvent(new Event("auth-expired"));
      throw new Error(
        "Your session expired. Please log in again."
      );
    }
  }

  if (auth && response.status === 401) {
    clearTokens();
    window.dispatchEvent(new Event("auth-expired"));
  }

  const data = await parseResponse(response);

  if (!response.ok) {
    throw new Error(
      formatError(data) || `HTTP ${response.status}`
    );
  }

  return data;
}

export async function listPage(resource, params = {}, auth = true) {
  const query = new URLSearchParams(params);
  const suffix = query.size ? "?" + query.toString() : "";
  return api(`/api/v2/${resource}/${suffix}`, { auth });
}

export async function listAll(resource, params = {}, auth = true) {
  const results = [];
  let page = 1;
  while (true) {
    const response = await listPage(resource, { ...params, page, page_size: 100 }, auth);
    if (Array.isArray(response)) return response;
    results.push(...response.results);
    if (!response.next) return results;
    page += 1;
  }
}

export const trailsApi = {
  list: (params) => listPage("trails", params, false),
  all: () => listAll("trails", {}, false),
  save: (id, body) => api(`/api/v2/trails/${id ? id + "/" : ""}`, { method: id ? "PATCH" : "POST", body }),
  remove: (id) => api(`/api/v2/trails/${id}/`, { method: "DELETE" }),
  difficulties: () => api("/api/v2/trails/difficulties/", { auth: false }),
};
export const hikesApi = {
  list: (params) => listPage("hikes", params, false),
  registrations: () => api("/api/v2/registrations/"),
  join: (id, body) => api(`/api/v2/hikes/${id}/participants/`, { method: "POST", body }),
  leave: (id) => api(`/api/v2/registrations/${id}/`, { method: "DELETE" }),
  participants: (id) => api(`/api/v2/hikes/${id}/participants/`, { auth: false }),
};
export const safetyApi = {
  list: () => api("/api/v2/safety-plans/"),
  save: (id, body) => api(`/api/v2/safety-plans/${id ? id + "/" : ""}`, { method: id ? "PATCH" : "POST", body }),
  remove: (id) => api(`/api/v2/safety-plans/${id}/`, { method: "DELETE" }),
  checkIn: (id) => api(`/api/v2/safety-plans/${id}/check_in/`, { method: "POST" }),
  location: (id, body) => api(`/api/v2/safety-plans/${id}/location/`, { method: "POST", body }),
  createBuddy: (plan) => api("/api/v2/buddy-watches/", { method: "POST", body: { plan } }),
  buddy: (token) => api(`/api/safety/buddy/${token}/`, { auth: false }),
};
