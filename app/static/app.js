const cards = document.getElementById("cards");
const seedStatus = document.getElementById("seed-status");
const refreshButton = document.getElementById("refresh-button");
const seedButton = document.getElementById("seed-button");

async function fetchJson(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const error = await response.text();
    throw new Error(error || "Request failed");
  }
  return response.json();
}

function renderOutput(output) {
  return `<pre>${JSON.stringify(output, null, 2)}</pre>`;
}

function approvalButtons(pr) {
  if (!pr.awaiting_step) {
    return "";
  }
  return `
    <div class="actions">
      <button class="secondary" data-repo="${pr.repository}" data-pr="${pr.pr_number}" data-step="${pr.awaiting_step}" data-decision="approved">Approve step ${pr.awaiting_step}</button>
      <button data-repo="${pr.repository}" data-pr="${pr.pr_number}" data-step="${pr.awaiting_step}" data-decision="rejected">Reject step ${pr.awaiting_step}</button>
    </div>
  `;
}

function renderCard(pr) {
  const outputs = pr.outputs
    .map((item) => `
      <div>
        <span class="badge">Step ${item.step_number}</span>
        <strong>${item.agent_name}</strong>
        ${renderOutput(item.output)}
      </div>
    `)
    .join("");
  return `
    <article class="card">
      <h3>#${pr.pr_number} ${pr.title}</h3>
      <p class="meta">${pr.repository}</p>
      <p>
        <span class="badge">${pr.status}</span>
        <span class="badge">Current step ${pr.current_step}</span>
        ${pr.final_decision ? `<span class="badge">${pr.final_decision}</span>` : ""}
      </p>
      ${pr.summary ? `<p>${pr.summary}</p>` : ""}
      ${approvalButtons(pr)}
      <div>${outputs}</div>
    </article>
  `;
}

async function loadPullRequests() {
  const prs = await fetchJson("/api/pull-requests");
  cards.innerHTML = prs.length
    ? prs.map(renderCard).join("")
    : "<p>No PRs yet. Run the sample PR to start the pipeline.</p>";

  for (const button of cards.querySelectorAll("button[data-pr]")) {
    button.addEventListener("click", async () => {
      const body = {
        step_number: Number(button.dataset.step),
        decision: button.dataset.decision,
        actor: "dashboard-user",
        source: "dashboard",
      };
      await fetchJson(`/api/pull-requests/${button.dataset.repo}/${button.dataset.pr}/approval`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      await loadPullRequests();
    });
  }
}

async function seedExample() {
  seedStatus.textContent = "Creating demo PR and starting pipeline...";
  const payload = {
    pr_number: 101,
    repository: "acme/platform",
    title: "Add user profile caching",
    description: "Adds profile caching in the service layer and introduces cache invalidation hooks.",
    base_branch: "main",
    head_branch: "feature/profile-cache",
    author: "developer-1",
    files: [
      {
        filename: "services/profile_cache.py",
        status: "modified",
        patch: "CACHE_TTL = 300\n# TODO make ttl configurable\ntry:\n    cached = store.get(user_id)\nexcept Exception:\n    cached = None\n",
        additions: 18,
        deletions: 2,
        changes: 20
      },
      {
        filename: "services/profile_service.py",
        status: "modified",
        patch: "def get_profile(user_id, ttl=300):\n    return cache.fetch(user_id, ttl=ttl)\n",
        additions: 14,
        deletions: 3,
        changes: 17
      }
    ]
  };
  const result = await fetchJson("/api/pull-requests", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  seedStatus.textContent = JSON.stringify(result, null, 2);
  await loadPullRequests();
}

refreshButton.addEventListener("click", loadPullRequests);
seedButton.addEventListener("click", seedExample);

loadPullRequests().catch((error) => {
  seedStatus.textContent = error.message;
});
