const BASE_URL = "http://localhost:8000";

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