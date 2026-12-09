const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export async function loginAdmin(username, password) {
  const formData = new URLSearchParams();
  formData.append("username", username);
  formData.append("password", password);

  const response = await fetch(`${API_BASE}/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: formData,
  });

  if (!response.ok) {
    throw new Error("Invalid credentials. Authentication rejected by Gatekeeper.");
  }

  const data = await response.json();
  return data.access_token;
}

export async function fetchDashboardSummary(token) {
  const response = await fetch(`${API_BASE}/dashboard/summary`, {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  if (response.status === 401) {
    throw new Error("UNAUTHORIZED");
  }
  if (!response.ok) {
    throw new Error(`API Error: ${response.status}`);
  }

  return response.json();
}