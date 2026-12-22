const TOKEN_KEY = "vault_access_token";

const loginSection = document.getElementById("login-section");
const adminSection = document.getElementById("admin-section");
const loginForm = document.getElementById("login-form");
const loginError = document.getElementById("login-error");
const adminError = document.getElementById("admin-error");
const createClientForm = document.getElementById("create-client-form");
const logoutBtn = document.getElementById("logout-btn");
const currentUserLabel = document.getElementById("current-user-label");
const clientsTbody = document.getElementById("clients-tbody");
const auditTbody = document.getElementById("audit-tbody");

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function showError(el, message) {
  el.textContent = message;
  el.classList.remove("hidden");
}

function hideError(el) {
  el.textContent = "";
  el.classList.add("hidden");
}

/** Универсальный POST-запрос к REST-эндпоинтам (/auth/login и т.п.). */
async function api(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.detail || `HTTP ${response.status}`);
  }
  return data;
}

/** Универсальный POST-запрос к GraphQL с Bearer-токеном из localStorage. */
async function gql(query, variables = {}) {
  const token = localStorage.getItem(TOKEN_KEY);
  const headers = { "Content-Type": "application/json" };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch("/graphql/", {
    method: "POST",
    headers,
    body: JSON.stringify({ query, variables }),
  });
    const payload = await response.json();
  if (payload.errors && payload.errors.length > 0) {
    throw new Error(payload.errors[0].message);
  }
  if (!response.ok) {
    throw new Error(`GraphQL HTTP ${response.status}`);
  }
  return payload.data;
}

function renderClients(clients) {
  if (!clients.length) {
    clientsTbody.innerHTML = '<tr><td colspan="5">Клиентов пока нет</td></tr>';
    return;
  }
  clientsTbody.innerHTML = clients
    .map(
      (c) => `
      <tr>
        <td>${escapeHtml(c.id)}</td>
        <td><code>${escapeHtml(c.clientId)}</code></td>
        <td>${escapeHtml(c.name)}</td>
        <td>${c.isConfidential ? "Confidential" : "Public"}</td>
        <td>${escapeHtml(c.createdAt)}</td>
      </tr>`
    )
    .join("");
}

function renderAudit(events) {
  if (!events.length) {
    auditTbody.innerHTML = '<tr><td colspan="5">Событий пока нет</td></tr>';
    return;
  }
  auditTbody.innerHTML = events
    .map(
      (ev) => `
      <tr>
        <td>${escapeHtml(ev.createdAt)}</td>
        <td><code>${escapeHtml(ev.eventType)}</code></td>
        <td>${escapeHtml(ev.actorId ?? "—")}</td>
        <td>${escapeHtml(ev.ip ?? "—")}</td>
        <td><code>${escapeHtml(ev.metadata ?? "")}</code></td>
      </tr>`
    )
    .join("");
}

async function loadDashboard() {
  hideError(adminError);
  try {
    const data = await gql(`
      query {
        me { email isAdmin }
        clients { id clientId name isConfidential createdAt }
        auditEvents(limit: 10) { eventType actorId ip metadata createdAt }
      }
    `);

    currentUserLabel.textContent = `Вы вошли как: ${data.me.email} (admin)`;
    renderClients(data.clients);
    renderAudit(data.auditEvents);

    loginSection.classList.add("hidden");
    adminSection.classList.remove("hidden");
  } catch (err) {
    localStorage.removeItem(TOKEN_KEY);
    adminSection.classList.add("hidden");
    loginSection.classList.remove("hidden");
    showError(loginError, err.message);
  }
}

loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  hideError(loginError);
  const email = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value;

  try {
    const res = await api("/auth/login", { email, password });
    localStorage.setItem(TOKEN_KEY, res.access_token);
    loginForm.reset();
    await loadDashboard();
  } catch (err) {
    showError(loginError, err.message);
  }
});

createClientForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  hideError(adminError);
  const name = document.getElementById("client-name").value.trim();
  const isConfidential = document.getElementById("client-confidential").checked;

  try {
    await gql(
      `
      mutation CreateClient($name: String!, $isConfidential: Boolean!) {
        createClient(name: $name, isConfidential: $isConfidential) {
          id
          clientId
          name
        }
      }
      `,
      { name, isConfidential }
    );
    createClientForm.reset();
    await loadDashboard();
  } catch (err) {
    showError(adminError, err.message);
  }
});

logoutBtn.addEventListener("click", () => {
  localStorage.removeItem(TOKEN_KEY);
  adminSection.classList.add("hidden");
  loginSection.classList.remove("hidden");
});

if (localStorage.getItem(TOKEN_KEY)) {
  loadDashboard();
}