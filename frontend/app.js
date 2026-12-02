(() => {
  const API_ROOT = window.FOREGRID_API_URL || "";
  const KEY_SLOT = "foregrid.organization_api_key";
  const app = document.getElementById("app");
  const state = {
    apiKey: sessionStorage.getItem(KEY_SLOT) || "",
    organization: null,
    datasets: [],
    imports: [],
    models: [],
    activeDataset: null,
    activeImport: null,
    forecast: null,
    backtest: null,
    page: "overview",
    search: "",
    modal: "",
    busy: false,
  };

  const paths = {
    grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v6c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 11v6c0 1.7 3.6 3 8 3 1.4 0 2.7-.1 3.8-.4"/><path d="M20 11v2"/>',
    chart: '<path d="M3 3v18h18"/><path d="m7 14 4-4 4 3 6-7"/>',
    brain: '<path d="M12 18V5"/><path d="M15 13a4.2 4.2 0 0 0 3.8-6 4.5 4.5 0 0 0-7.5-3.2A4.5 4.5 0 0 0 4.5 7 4.2 4.2 0 0 0 8 13"/><path d="M7 13a3.5 3.5 0 0 0 1 6.8c1.7 0 2.8-.8 4-2.3 1.2 1.5 2.3 2.3 4 2.3a3.5 3.5 0 0 0 1-6.8"/><path d="M8 8c1.4 0 2.5.9 2.5 2"/><path d="M16 8c-1.4 0-2.5.9-2.5 2"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="m19.4 15 .1.1a1.7 1.7 0 1 1-2.4 2.4l-.1-.1a1.7 1.7 0 0 0-2.9 1.2v.2a1.7 1.7 0 1 1-3.4 0v-.2a1.7 1.7 0 0 0-2.9-1.2l-.1.1a1.7 1.7 0 1 1-2.4-2.4l.1-.1A1.7 1.7 0 0 0 4.2 12h-.2a1.7 1.7 0 1 1 0-3.4h.2a1.7 1.7 0 0 0 1.2-2.9l-.1-.1a1.7 1.7 0 1 1 2.4-2.4l.1.1a1.7 1.7 0 0 0 2.9-1.2v-.2a1.7 1.7 0 1 1 3.4 0v.2a1.7 1.7 0 0 0 2.9 1.2l.1-.1a1.7 1.7 0 1 1 2.4 2.4l-.1.1a1.7 1.7 0 0 0 1.2 2.9h.2a1.7 1.7 0 1 1 0 3.4h-.2a1.7 1.7 0 0 0-1.2 2.9Z"/>',
    upload: '<path d="M12 16V4"/><path d="m7 9 5-5 5 5"/><path d="M20 16.5v2A1.5 1.5 0 0 1 18.5 20h-13A1.5 1.5 0 0 1 4 18.5v-2"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    arrow: '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
    chevron: '<path d="m9 18 6-6-6-6"/>',
    calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 11h18"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    check: '<path d="m5 12 4 4L19 6"/>',
    spark: '<path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Z"/><path d="m19 15 .8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15Z"/>',
    file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6M8 13h8M8 17h8"/>',
    shield: '<path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z"/><path d="m9 12 2 2 4-4"/>',
    copy: '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/>',
    logout: '<path d="M10 17l5-5-5-5M15 12H3"/><path d="M12 3h6a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-6"/>',
    trend: '<path d="m3 17 6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
    box: '<path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 8 9 5 9-5M3 8v9l9 5 9-5V8M12 13v9"/>',
    menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
    close: '<path d="m18 6-12 12M6 6l12 12"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
    download: '<path d="M12 3v12m0 0 5-5m-5 5-5-5"/><path d="M5 21h14"/>',
    trash: '<path d="M3 6h18M8 6V4h8v2m3 0-1 14H6L5 6m4 4v6m6-6v6"/>',
    refresh: '<path d="M20 7v5h-5M4 17v-5h5"/><path d="M5.6 9A7 7 0 0 1 18 6l2 2M4 16l2 2a7 7 0 0 0 12.4-3"/>',
    table: '<path d="M3 4h18v16H3zM3 10h18M9 4v16M15 4v16"/>',
  };
  const icon = (name, cls = "icon") => `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true">${paths[name] || paths.spark}</svg>`;
  const esc = (value = "") => String(value).replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
  const initials = (value = "") => value.trim().split(/\s+/).slice(0, 2).map((part) => part[0] || "").join("").toUpperCase() || "F";
  const fmt = (value) => new Intl.NumberFormat(undefined, { maximumFractionDigits: 0 }).format(Number(value || 0));
  const fmtMetric = (value) => value == null || !Number.isFinite(Number(value)) ? "—" : new Intl.NumberFormat(undefined, { maximumFractionDigits: 2, minimumFractionDigits: 2 }).format(Number(value));
  const dateFmt = (value) => value ? new Date(value).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) : "—";
  const shortDate = (value) => value ? new Date(value).toLocaleDateString(undefined, { month: "short", day: "numeric" }) : "—";

  async function api(path, options = {}) {
    const headers = new Headers(options.headers || {});
    if (state.apiKey) headers.set("X-API-Key", state.apiKey);
    if (options.body && !(options.body instanceof FormData)) headers.set("Content-Type", "application/json");
    let response;
    try {
      response = await fetch(`${API_ROOT}${path}`, { ...options, headers });
    } catch (_error) {
      throw new Error("The service API is unavailable. Start the backend and try again.");
    }
    if (response.status === 204) return null;
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = body.detail;
      throw new Error(typeof detail === "string" ? detail : detail ? JSON.stringify(detail) : `Request failed (${response.status})`);
    }
    return body;
  }

  async function runJob(path, options = {}) {
    const queued = await api(path, options);
    const deadline = Date.now() + 60 * 60 * 1000;
    while (Date.now() < deadline) {
      const job = await api(`/api/v1/jobs/${encodeURIComponent(queued.job_id)}`);
      if (job.status === "succeeded") return job.result;
      if (job.status === "failed") throw new Error(job.error || "Background job failed after retries");
      await new Promise((resolve) => setTimeout(resolve, 1200));
    }
    throw new Error("This job is still running. Refresh the page and check the import status shortly.");
  }

  function toast(message, error = false, title = "") {
    const root = document.getElementById("toast-root");
    const item = document.createElement("div");
    item.className = `toast${error ? " error" : ""}`;
    if (title) { const bold = document.createElement("b"); bold.textContent = title; item.append(bold); }
    item.append(document.createTextNode(message));
    root.replaceChildren(item);
    window.setTimeout(() => item.remove(), 4200);
  }

  const landing = () => `
    <main class="landing">
      <nav class="landing-nav">
        <a href="#home" class="wordmark"><span class="brand-mark">f</span>foregrid<span class="wordmark-period">.</span></a>
        <div class="landing-links"><a href="#platform">Platform</a><a href="#how-it-works">How it works</a><a href="#about">About</a><a href="https://github.com/hishitm/foregrid-sales-intelligence" target="_blank" rel="noopener noreferrer">Source</a></div>
        <div class="landing-actions"><button class="btn btn-quiet" data-action="connect">Sign in</button><button class="btn btn-primary" data-action="signup">Create workspace ${icon("arrow")}</button></div>
      </nav>
      <section class="hero" id="home">
        <div class="hero-copy">
          <span class="eyebrow"><span class="eyebrow-dot"></span>Sales intelligence for ambitious teams</span>
          <h1>MAKE YOUR<br>NEXT MOVE<br><em>YOUR BEST.</em></h1>
          <p>Turn your company’s sales history into a clear, explainable forecast. One workspace to understand what happened, see what’s changing, and plan what comes next.</p>
          <div class="hero-cta"><button class="btn btn-primary" data-action="signup">Build your workspace ${icon("arrow")}</button><button class="btn btn-secondary" data-action="connect">Sign in to Foregrid</button></div>
          <div class="hero-note">${icon("shield")} Your company’s data stays isolated in its own workspace.</div>
        </div>
        <div class="hero-preview" aria-label="Illustration of the Foregrid sales forecasting workspace">
          <div class="preview-orbit preview-orbit-one"></div><div class="preview-orbit preview-orbit-two"></div>
          <div class="preview-shell">
            <div class="preview-bar"><span class="preview-title"><span class="preview-live"></span> Foregrid / Revenue</span><span class="preview-tag">ILLUSTRATIVE</span></div>
            <div class="preview-grid"><div class="preview-kpi"><span>Revenue signal</span><strong>—</strong><small>Connect your history</small></div><div class="preview-kpi"><span>Forecast horizon</span><strong>12 mo</strong><small>Configurable by team</small></div><div class="preview-kpi"><span>Model review</span><strong>Ready</strong><small>Human approved</small></div></div>
            <div class="preview-chart"><div class="preview-chart-header"><strong>Sales trajectory</strong><span>Actuals <i></i> Projection <b></b></span></div><svg viewBox="0 0 520 155" preserveAspectRatio="none" role="img" aria-label="Illustrative historical and forecast sales trend"><defs><linearGradient id="previewFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#2a9d40" stop-opacity=".28"/><stop offset="1" stop-color="#2a9d40" stop-opacity="0"/></linearGradient></defs><path class="preview-area" d="M2 126 C24 118 32 123 53 110 S84 113 106 91 S138 101 157 84 S185 94 205 72 S237 80 256 67 S284 74 303 53 S333 65 354 45 S386 51 405 39 L518 13 L518 155 L2 155Z" fill="url(#previewFill)"/><path class="preview-actual" d="M2 126 C24 118 32 123 53 110 S84 113 106 91 S138 101 157 84 S185 94 205 72 S237 80 256 67 S284 74 303 53 S333 65 354 45 S386 51 405 39" fill="none" stroke="#2a9d40" stroke-width="3" stroke-linecap="round"/><path class="preview-projection" d="M405 39 C437 48 457 27 477 34 S499 20 518 13" fill="none" stroke="#9ae76e" stroke-width="3" stroke-dasharray="7 7" stroke-linecap="round"/><path class="preview-gridline" d="M2 146H518M2 106H518M2 66H518M2 26H518"/></svg><div class="preview-legend"><span><i class="legend-dot"></i>Historical sales</span><span><i class="legend-dot forecast"></i>Forecast range</span></div></div>
          </div>
          <div class="preview-floating"><span class="float-icon">${icon("spark")}</span><span><b>Built around your data</b><small>Explainable by design</small></span><span class="float-arrow">↗</span></div>
        </div>
      </section>
      <div class="signal-marquee" aria-label="Revenue · demand · margin · growth"><div class="signal-track" aria-hidden="true"><span>REVENUE</span><i>✳</i><span>DEMAND</span><i>✳</i><span>MARGIN</span><i>✳</i><span>GROWTH</span><i>✳</i><span>REVENUE</span><i>✳</i><span>DEMAND</span><i>✳</i><span>MARGIN</span><i>✳</i><span>GROWTH</span><i>✳</i></div></div>
      <div class="proof-strip"><span class="proof-lead">A clearer view for</span><strong>Sales operations</strong><strong>Finance teams</strong><strong>Growing businesses</strong><strong>Multi-location teams</strong></div>
      <section class="landing-section" id="platform"><div class="section-heading"><span class="eyebrow"><span class="eyebrow-dot"></span>See the signal in your sales</span><h2>From scattered exports<br>to <em>a sharper next move.</em></h2><p>Bring your sales data together, inspect it before modeling, then forecast with a workflow your team can review and explain.</p></div>
        <div class="feature-grid"><article class="feature-card"><span class="feature-index">01 / DATA</span><span class="feature-icon">${icon("database")}</span><h3>Know what’s in your data</h3><p>Inspect date coverage, missing values, sales fields and product or location dimensions before a model is trained.</p><span class="feature-link">Start with a clear picture ${icon("arrow")}</span></article><article class="feature-card"><span class="feature-index">02 / FORECAST</span><span class="feature-icon">${icon("chart")}</span><h3>Forecast with context</h3><p>Compare a learned model with a seasonal baseline, review validation metrics, and choose when a candidate is ready.</p><span class="feature-link">See beyond the trend ${icon("arrow")}</span></article><article class="feature-card"><span class="feature-index">03 / CONTROL</span><span class="feature-icon">${icon("shield")}</span><h3>Keep each company separate</h3><p>Give each business its own workspace and API key, with datasets and forecasts scoped to its organization.</p><span class="feature-link">Built for multiple teams ${icon("arrow")}</span></article></div>
      </section>
      <section class="landing-section about-section" id="about">
        <div class="section-heading"><span class="eyebrow"><span class="eyebrow-dot"></span>About Foregrid</span><h2>Make the forecast<br><em>reviewable.</em></h2><p>Foregrid is a multi-company sales intelligence project that takes a business from raw sales exports to an explainable forecast workflow.</p></div>
        <div class="about-grid">
          <article class="about-card"><span class="feature-index">THE PROJECT</span><h3>From export to decision support</h3><p>Teams can upload CSV or Parquet sales data, inspect its quality, choose the time-series grain, and normalize observations. Foregrid evaluates gradient-boosting, random-forest, and ridge candidates against a seasonal baseline, then lets a team review and promote a model before forecasting.</p><p>Forecast quality depends on the data and validation period. The live demo uses synthetic data so visitors can explore the workflow without exposing a company’s sales records.</p><a class="about-link" href="https://github.com/hishitm/foregrid-sales-intelligence" target="_blank" rel="noopener noreferrer">Read the source on GitHub ↗</a></article>
          <article class="about-card about-stack"><span class="feature-index">HOW IT IS BUILT</span><h3>A practical full-stack system</h3><dl><div><dt>API and jobs</dt><dd>Python · FastAPI · durable background work</dd></div><div><dt>Data layer</dt><dd>PostgreSQL · SQLAlchemy · tenant row-level security</dd></div><div><dt>Forecasting</dt><dd>Scikit-learn · time-ordered validation · seasonal baseline</dd></div><div><dt>Interface</dt><dd>Responsive JavaScript · accessible HTML · CSS motion</dd></div></dl><a class="about-link" href="/docs" target="_blank" rel="noopener noreferrer">Explore the API docs ↗</a></article>
        </div>
      </section>
      <section class="closing-band" id="how-it-works"><div><span class="eyebrow"><span class="eyebrow-dot"></span>Start with your company’s data</span><h2>Make room for a better<br><em>next decision.</em></h2></div><button class="btn btn-primary" data-action="signup">Create your workspace ${icon("arrow")}</button></section>
      <footer class="landing-footer"><a href="#home" class="wordmark"><span class="brand-mark">f</span>foregrid<span class="wordmark-period">.</span></a><span>Sales intelligence for teams that plan ahead</span><div class="footer-links"><a href="#about">About</a><a href="/docs">API docs</a><a href="https://github.com/hishitm/foregrid-sales-intelligence" target="_blank" rel="noopener noreferrer">GitHub ↗</a></div></footer>
    </main>`;

  function modalShell(title, subtitle, content, wide = false) {
    return `<div class="modal-backdrop" data-action="backdrop"><section class="modal${wide ? " wide" : ""}" role="dialog" aria-modal="true" aria-labelledby="modal-title"><div class="modal-head"><div><h2 id="modal-title">${title}</h2>${subtitle ? `<p>${subtitle}</p>` : ""}</div>${state.modal === "created-key" ? "" : `<button class="modal-close" data-action="close-modal" aria-label="Close">${icon("close")}</button>`}</div>${content}</section></div>`;
  }

  function showSignupModal() {
    state.modal = "signup";
    render();
    document.getElementById("organization-name")?.focus();
  }

  function showConnectModal() {
    state.modal = "connect";
    render();
    document.getElementById("api-key-input")?.focus();
  }

  function modalMarkup() {
    if (state.modal === "signup") return modalShell("Create your company workspace", "Set up a separate workspace for your organization.", `
      <form id="signup-form"><div class="form-grid"><div class="field full"><label for="organization-name">Company name</label><input id="organization-name" name="name" required minlength="2" maxlength="200" placeholder="Acme Retail" /></div><div class="field full"><label for="organization-slug">Workspace URL name</label><input id="organization-slug" name="slug" required minlength="3" maxlength="80" pattern="[a-z0-9]+(?:-[a-z0-9]+)*" placeholder="acme-retail" /><span class="hint">Lowercase letters, numbers and hyphens.</span></div></div><div class="modal-actions"><button class="btn btn-secondary" type="button" data-action="close-modal">Cancel</button><button class="btn btn-primary" type="submit">Create workspace ${icon("arrow")}</button></div></form>`);
    if (state.modal === "connect") return modalShell("Connect to your workspace", "Paste the organization API key issued when your workspace was created.", `
      <form id="connect-form"><div class="field"><label for="api-key-input">Organization API key</label><input id="api-key-input" name="api_key" required autocomplete="off" placeholder="bi_live_…" /></div><p class="hint">The key stays in this browser tab’s session. You can clear it by signing out.</p><div class="modal-actions"><button class="btn btn-secondary" type="button" data-action="close-modal">Cancel</button><button class="btn btn-primary" type="submit">Connect workspace</button></div></form>`);
    if (state.modal === "created-key") return modalShell("Save your workspace key", "This key is shown only once. Copy it now and store it somewhere secure.", `
      <div class="notice warning">Anyone with this key can access this organization’s workspace. Treat it like a password.</div><div class="key-display" id="new-key-value" style="margin-top:12px">${esc(state.newKey || "")}</div><div class="modal-actions"><button class="btn btn-secondary" data-action="copy-key">${icon("copy")} Copy key</button><button class="btn btn-primary" data-action="enter-workspace">I saved it — continue</button></div>`);
    if (state.modal === "create-dataset") return modalShell("Create a dataset", "Start with a sales export. You can review its fields before forecasting.", `
      <form id="dataset-form"><div class="form-grid"><div class="field full"><label for="dataset-name">Dataset name</label><input id="dataset-name" name="name" required maxlength="200" placeholder="North America sales" /></div><div class="field full"><label for="dataset-description">Description <span class="muted">· optional</span></label><textarea id="dataset-description" name="description" placeholder="What sales activity does this file represent?"></textarea></div><div class="field full"><label for="dataset-file">Sales data file <span class="muted">· optional</span></label><input id="dataset-file" name="file" type="file" accept=".csv,.parquet,text/csv,application/vnd.apache.parquet" /><span class="hint">CSV or Parquet, up to 100 MB. Your raw upload is retained with its import record.</span></div></div><div class="modal-actions"><button class="btn btn-secondary" type="button" data-action="close-modal">Cancel</button><button class="btn btn-primary" type="submit">Create dataset ${icon("arrow")}</button></div></form>`);
    if (state.modal === "upload") return modalShell("Upload a sales export", "The new import will be profiled before you configure its fields.", `
      <form id="upload-form"><div class="field"><label for="upload-file">CSV or Parquet file</label><input id="upload-file" name="file" type="file" required accept=".csv,.parquet,text/csv,application/vnd.apache.parquet" /><span class="hint">Maximum 100 MB.</span></div><div class="modal-actions"><button class="btn btn-secondary" type="button" data-action="close-modal">Cancel</button><button class="btn btn-primary" type="submit">Upload and profile</button></div></form>`);
    return "";
  }

  function sidebarNav() {
    const items = [
      ["overview", "Overview", "grid"], ["datasets", "Data sets", "database"],
      ["forecasts", "Forecasts", "chart"], ["models", "Models", "brain"],
    ];
    return items.map(([key, label, symbol]) => `<button class="nav-item${state.page === key ? " active" : ""}" data-action="navigate" data-page="${key}">${icon(symbol)}<span>${label}</span>${key === "datasets" && state.datasets.length ? `<span class="nav-badge">${state.datasets.length}</span>` : ""}</button>`).join("");
  }

  function workspaceShell(content) {
    const orgName = state.organization?.name || "Your workspace";
    return `<div class="workspace"><aside class="sidebar" id="sidebar"><a href="#" class="wordmark" data-action="navigate" data-page="overview"><span class="brand-mark">f</span>foregrid</a><div class="workspace-label">Workspace</div><nav class="nav-list">${sidebarNav()}</nav><div class="sidebar-bottom"><div class="help-card"><b>Make your first forecast</b><p>Import sales history, map the key fields, then compare a model with its baseline.</p><button data-action="create-dataset">Create a data set ${icon("arrow")}</button></div><div class="sidebar-company"><span class="company-avatar">${esc(initials(orgName))}</span><span><strong>${esc(orgName)}</strong><small>${esc(state.organization?.plan || "Company workspace")}</small></span></div></div></aside><div class="overlay" id="nav-overlay" data-action="close-nav"></div>
      <div class="workspace-main"><header class="topbar"><div class="topbar-left"><button class="mobile-menu" data-action="open-nav" aria-label="Open navigation">${icon("menu")}</button><span class="topbar-label">${esc(orgName)}</span><span class="crumb">/ &nbsp;<b>${esc(pageTitle())}</b></span></div><div class="topbar-right"><label class="topbar-search">${icon("search")}<input id="global-search" value="${esc(state.search)}" placeholder="Search data sets" aria-label="Search data sets" style="width:115px;border:0;outline:0;background:transparent;font-size:10px;color:#546278"/><kbd>/</kbd></label><span class="topbar-divider"></span><button class="btn btn-primary btn-small" data-action="create-dataset">${icon("plus")} New data set</button><button class="topbar-avatar" data-action="navigate" data-page="settings" aria-label="Organization settings">${esc(initials(orgName))}</button></div></header><main class="page-wrap" id="page-content">${content}</main></div></div>${modalMarkup()}`;
  }

  function pageTitle() {
    if (state.page === "dataset-detail") return state.activeDataset?.name || "Data set";
    return ({ overview: "Overview", datasets: "Data sets", forecasts: "Forecasts", models: "Models", settings: "Settings" })[state.page] || "Overview";
  }

  function pageHeader(title, subtitle, actions = "") {
    return `<div class="page-header"><div><h1>${title}</h1><p>${subtitle}</p></div>${actions ? `<div class="page-actions">${actions}</div>` : ""}</div>`;
  }

  function statCard(label, value, sub, symbol, accent = "") {
    return `<article class="stat-card"><div class="stat-top"><span>${label}</span><span class="stat-icon">${icon(symbol)}</span></div><div class="stat-value">${value}</div><div class="stat-foot">${accent ? `<span class="up">${accent}</span> ` : ""}${sub}</div></article>`;
  }

  function datasetTable(datasets = state.datasets, limit = null) {
    const matching = datasets.filter((item) => `${item.name} ${item.description || ""}`.toLowerCase().includes(state.search.toLowerCase()));
    const shown = limit ? matching.slice(0, limit) : matching;
    if (!shown.length) return `<div class="empty-state"><span class="empty-icon">${icon("database")}</span><h3>${state.search ? "No matching data sets" : "Your workspace is ready for data"}</h3><p>${state.search ? "Try another name or description." : "Create a dataset and upload a sales export. Foregrid will profile its columns before you choose what to forecast."}</p>${state.search ? "" : `<button class="btn btn-primary btn-small" data-action="create-dataset">${icon("plus")} Create a data set</button>`}</div>`;
    return `<div class="table-scroll"><table><thead><tr><th>DATA SET</th><th>STATUS</th><th>CREATED</th><th>LAST UPDATED</th><th></th></tr></thead><tbody>${shown.map((item) => `<tr><td><button class="link-button table-primary" data-action="open-dataset" data-id="${esc(item.id)}"><span class="table-icon">${icon("database")}</span><span>${esc(item.name)}<small style="display:block;color:#9aa4b1;font-size:9px;font-weight:400;margin-top:3px">${esc(item.description || "Sales data")}</small></span></button></td><td><span class="status ${esc(item.status)}">${esc(String(item.status || "new").replaceAll("_", " "))}</span></td><td>${dateFmt(item.created_at)}</td><td>${dateFmt(item.updated_at)}</td><td><button class="btn btn-quiet btn-small" data-action="open-dataset" data-id="${esc(item.id)}">Open ${icon("chevron")}</button></td></tr>`).join("")}</tbody></table></div>`;
  }

  function barChart(datasets, importStats) {
    const rows = datasets.map((dataset) => ({ name: dataset.name, count: importStats[dataset.id]?.rows || 0, id: dataset.id })).slice(0, 6);
    const max = Math.max(1, ...rows.map((row) => row.count));
    if (!rows.length || rows.every((row) => row.count === 0)) return `<div class="chart-empty"><div><b>Dataset activity appears here</b>Upload a file to see processed row counts.</div></div>`;
    return `<div style="display:grid;gap:14px;padding:8px 1px">${rows.map((row) => `<div style="display:grid;grid-template-columns:minmax(90px,1fr) 2.2fr 50px;align-items:center;gap:12px"><button data-action="open-dataset" data-id="${esc(row.id)}" class="link-button" style="overflow:hidden;text-align:left;text-overflow:ellipsis;white-space:nowrap;color:#9ba796;font-size:10px">${esc(row.name)}</button><div style="height:9px;border-radius:9px;background:#202820;overflow:hidden"><div style="height:100%;width:${Math.max(row.count ? 4 : 0, row.count / max * 100)}%;background:linear-gradient(90deg,#83dc67,#2a9d40);border-radius:9px"></div></div><span style="text-align:right;color:#a7b2a4;font-size:10px">${fmt(row.count)}</span></div>`).join("")}</div>`;
  }

  function overviewPage(stats = { imports: {}, rows: 0, importsCount: 0 }) {
    const ready = state.datasets.filter((dataset) => dataset.status === "ready").length;
    const thisMonth = new Date(); thisMonth.setDate(1); thisMonth.setHours(0, 0, 0, 0);
    const recent = state.datasets.slice().sort((a, b) => new Date(b.updated_at) - new Date(a.updated_at)).slice(0, 5);
    const recentRows = recent.length ? `<div class="table-card card"><div class="card-head"><div><h2>Recently updated</h2><p>Your latest data sets and their current processing state</p></div><button class="btn btn-quiet btn-small" data-action="navigate" data-page="datasets">View all ${icon("arrow")}</button></div>${datasetTable(recent)}</div>` : `<div class="card">${datasetTable([])}</div>`;
    return `${pageHeader(`Good ${greeting()}, ${esc((state.organization?.name || "team").split(" ")[0])}`, "Here’s the current state of your sales intelligence workspace.", `<span class="date-pill">${icon("calendar")}${new Date().toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })}</span><button class="btn btn-primary" data-action="create-dataset">${icon("plus")} New data set</button>`)}
      <section class="stat-grid">${statCard("Data sets", fmt(state.datasets.length), "Sales sources in your workspace", "database")}${statCard("Ready to forecast", fmt(ready), "Mapped and ingested data", "check")}${statCard("Sales observations", fmt(stats.rows), "Normalized time-series rows", "chart")}${statCard("Imports this month", fmt(stats.importsCount), "Files profiled this month", "upload")}</section>
      <section class="grid-two"><article class="card"><div class="card-head"><div><h2>Data coverage</h2><p>Normalized observations by dataset</p></div><span class="date-pill">${icon("database")} All data sets</span></div><div class="card-body">${barChart(state.datasets, stats.imports)}</div></article><article class="card"><div class="card-head"><div><h2>Suggested next steps</h2><p>Build an auditable forecast in a few steps</p></div></div><div class="card-body"><div class="activity-list">${[
      ["database", "Add your first sales dataset", "Upload a CSV or Parquet file from your business."],
      ["table", "Review the data profile", "Check date ranges, missing values, and target candidates."],
      ["brain", "Train and compare a model", "Compare the model with seasonal-naive on a holdout."],
    ].map(([symbol, title, copy]) => `<div class="activity-item"><span class="activity-mark">${icon(symbol)}</span><span><b>${title}</b><small>${copy}</small></span></div>`).join("")}</div></div></article></section>${recentRows}`;
  }

  function datasetsPage() {
    return `${pageHeader("Data sets", "Manage your sales sources, imports, and data quality profiles.", `<button class="btn btn-primary" data-action="create-dataset">${icon("plus")} Create data set</button>`)}<section class="card table-card"><div class="card-head"><div><h2>All data sets</h2><p>${state.datasets.length} in this company workspace</p></div><span class="date-pill">${icon("shield")} Organization-scoped</span></div>${datasetTable()}</section>`;
  }

  function greeting() {
    const hour = new Date().getHours();
    return hour < 12 ? "morning" : hour < 17 ? "afternoon" : "evening";
  }

  function importStatusLabel(item) {
    const label = String(item.status || "uploaded").replaceAll("_", " ");
    return `<span class="status ${esc(item.status)}">${esc(label)}</span>`;
  }

  function renderProfile(profile) {
    if (!profile) return "";
    const cols = profile.columns || [];
    return `<article class="card"><div class="card-head"><div><h2>Data profile</h2><p>${fmt(profile.row_count)} rows · ${fmt(profile.column_count)} columns · ${fmt(profile.duplicate_rows)} exact duplicate rows</p></div><span class="date-pill">${icon("spark")} Review before forecasting</span></div><div class="profile-columns"><div class="profile-col head"><span>Column</span><span>Type</span><span>Nulls</span><span>Distinct</span><span>Range / examples</span></div>${cols.map((col) => `<div class="profile-col"><b title="${esc(col.name)}">${esc(col.name)}</b><span>${esc(col.inferred_type)}</span><span>${fmt(col.null_count)} <small class="muted">(${esc(col.null_percent)}%)</small></span><span>${fmt(col.distinct_count)}</span><span>${col.numeric_summary ? `${esc(col.numeric_summary.min)} – ${esc(col.numeric_summary.max)}` : col.date_min ? `${dateFmt(col.date_min)} – ${dateFmt(col.date_max)}` : esc((col.sample_values || []).slice(0, 2).join(", "))}</span></div>`).join("")}</div>${profile.candidate_date_columns?.length || profile.candidate_target_columns?.length ? `<div style="padding:12px 14px;border-top:1px solid #28342a"><div class="pill-row">${(profile.candidate_date_columns || []).map((name) => `<span class="pill">Date candidate · ${esc(name)}</span>`).join("")}${(profile.candidate_target_columns || []).map((name) => `<span class="pill">Target candidate · ${esc(name)}</span>`).join("")}</div></div>` : ""}</article>`;
  }

  function selectOptions(columns, selected, candidates = []) {
    const ordered = [...new Set([...candidates, ...columns.map((col) => col.name)])];
    return ordered.map((name) => `<option value="${esc(name)}" ${selected === name ? "selected" : ""}>${esc(name)}</option>`).join("");
  }

  function mappingCard(dataset, importItem) {
    const profile = importItem?.profile;
    if (!profile) return "";
    const columns = profile.columns || [];
    const old = dataset.column_mapping || {};
    const dateSelected = old.date_column || profile.candidate_date_columns?.[0] || "";
    const targetSelected = old.target_column || profile.candidate_target_columns?.[0] || "";
    const multiselect = (id, label, selected, hint) => `<div class="field"><label for="${id}">${label}</label><select id="${id}" multiple size="4">${columns.map((col) => `<option value="${esc(col.name)}" ${(selected || []).includes(col.name) ? "selected" : ""}>${esc(col.name)}</option>`).join("")}</select><span class="hint">${hint}</span></div>`;
    return `<article class="card"><div class="card-head"><div><h2>Configure your sales grain</h2><p>Choose what each time-series row represents. This controls data aggregation and forecast interpretation.</p></div><span class="date-pill">${icon("settings")} Review the mapping</span></div><form id="mapping-form" class="card-body"><div class="form-grid"><div class="field"><label for="map-date">Date / time column</label><select id="map-date" required>${selectOptions(columns, dateSelected, profile.candidate_date_columns)}</select></div><div class="field"><label for="map-target">Measure to forecast</label><select id="map-target" required>${selectOptions(columns, targetSelected, profile.candidate_target_columns)}</select></div>${multiselect("map-series", "Series identifiers", old.series_columns || [], "Select product, location, or other fields that define distinct series.")}${multiselect("map-dimensions", "Descriptive dimensions", old.dimension_columns || [], "These fields appear with results. Include them as series identifiers if they change over time.")}<div class="field"><label for="map-frequency">Forecast frequency</label><select id="map-frequency"><option value="D" ${old.frequency === "D" || !old.frequency ? "selected" : ""}>Daily</option><option value="W" ${old.frequency === "W" ? "selected" : ""}>Weekly</option><option value="M" ${old.frequency === "M" ? "selected" : ""}>Monthly</option><option value="Q" ${old.frequency === "Q" ? "selected" : ""}>Quarterly</option></select></div><div class="field"><label for="map-timezone">Source timezone</label><input id="map-timezone" value="${esc(old.timezone || "UTC")}" placeholder="UTC or America/New_York" required /><span class="hint">An IANA timezone. Daily and weekly buckets use this local calendar.</span></div><div class="field full"><label for="map-missing">Missing time periods</label><select id="map-missing"><option value="error" ${old.missing_period_policy !== "zero" ? "selected" : ""}>Flag gaps for review (recommended)</option><option value="zero" ${old.missing_period_policy === "zero" ? "selected" : ""}>Fill missing periods with zero</option></select><span class="hint">Choose zero only if the source omits a row when there were no sales. Otherwise fill gaps in the source first.</span></div><div class="field full"><label for="map-target-kind">Measure type</label><select id="map-target-kind"><option value="revenue" ${old.target_kind === "revenue" || !old.target_kind ? "selected" : ""}>Revenue</option><option value="units" ${old.target_kind === "units" ? "selected" : ""}>Units</option><option value="orders" ${old.target_kind === "orders" ? "selected" : ""}>Orders</option><option value="margin" ${old.target_kind === "margin" ? "selected" : ""}>Margin / profit</option><option value="other" ${old.target_kind === "other" ? "selected" : ""}>Other measure</option></select></div></div><div class="modal-actions"><button class="btn btn-primary" type="submit">Save mapping ${icon("arrow")}</button></div></form></article>`;
  }

  function importsCard() {
    if (!state.imports.length) return `<article class="card"><div class="card-head"><div><h2>Imports</h2><p>Uploaded sales files and their processing status</p></div><button class="btn btn-secondary btn-small" data-action="upload">${icon("upload")} Upload file</button></div><div class="empty-state"><span class="empty-icon">${icon("upload")}</span><h3>No sales file uploaded yet</h3><p>Start with a CSV or Parquet export. The service will profile columns and show quality indicators before mapping.</p><button class="btn btn-primary btn-small" data-action="upload">Choose a file</button></div></article>`;
    return `<article class="card table-card"><div class="card-head"><div><h2>Imports</h2><p>${state.imports.length} file${state.imports.length === 1 ? "" : "s"} · retained with hash and row counts</p></div><button class="btn btn-secondary btn-small" data-action="upload">${icon("upload")} Upload file</button></div><div class="table-scroll"><table><thead><tr><th>FILE</th><th>STATUS</th><th>SIZE</th><th>ROWS LOADED</th><th>UPLOADED</th></tr></thead><tbody>${state.imports.map((item) => `<tr><td><span class="table-primary">${icon("file")} ${esc(item.filename)}</span><small style="display:block;color:#a1aab6;font-size:8px;margin:4px 0 0 37px">SHA-256 ${esc((item.sha256 || "").slice(0, 16))}…</small></td><td>${importStatusLabel(item)}</td><td>${(item.byte_size / 1048576).toFixed(1)} MB</td><td>${fmt(item.rows_loaded)}</td><td>${dateFmt(item.created_at)}</td></tr>`).join("")}</tbody></table></div></article>`;
  }

  function modelCards() {
    if (!state.models.length) return `<div class="empty-state"><span class="empty-icon">${icon("brain")}</span><h3>No trained models</h3><p>Ingest a mapped dataset first. Training compares a gradient-boosted model with a seasonal-naive baseline on a chronological holdout.</p></div>`;
    return `<div class="table-scroll"><table><thead><tr><th>VERSION</th><th>MODEL</th><th>VALIDATION MAE</th><th>SEASONAL BASELINE</th><th>STATE</th><th></th></tr></thead><tbody>${state.models.map((model) => `<tr><td><b>v${fmt(model.version)}</b><small style="display:block;color:#9aa4b1;font-size:8px;margin-top:3px">${dateFmt(model.created_at)}</small></td><td>${esc(model.algorithm.replaceAll("_", " "))}</td><td>${fmtMetric(model.metrics?.validation?.mae)}</td><td>${fmtMetric(model.metrics?.seasonal_naive_baseline?.mae)} <span class="${model.metrics?.beats_seasonal_naive_on_validation_mae ? "up" : "muted"}" style="font-size:9px">${model.metrics?.beats_seasonal_naive_on_validation_mae ? "· better MAE" : "· baseline"}</span></td><td><span class="status ${esc(model.status)}">${esc(model.status)}</span></td><td>${model.status === "candidate" ? `<button class="btn btn-secondary btn-small" data-action="promote-model" data-model-id="${esc(model.id)}">Promote</button>` : ""}</td></tr>`).join("")}</tbody></table></div>`;
  }

  function datasetDetailPage() {
    const dataset = state.activeDataset;
    if (!dataset) return `<div class="empty-state"><span class="loading"></span><p>Loading data set…</p></div>`;
    const latest = state.activeImport;
    const profile = latest?.profile;
    const ingested = latest?.status === "ingested" && latest?.mapping_signature !== "stale";
    const statusText = latest ? latest.status.replaceAll("_", " ") : "awaiting upload";
    const stage = (num, title, desc, done) => `<div class="activity-item"><span class="activity-mark" style="${done ? "background:#18301d;color:#83dc67" : ""}">${done ? icon("check") : `<b style="font-size:10px">${num}</b>`}</span><span><b>${title}</b><small>${desc}</small></span></div>`;
    return `${pageHeader(`<span style="display:flex;align-items:center;gap:10px"><button class="btn btn-quiet btn-small" data-action="navigate" data-page="datasets">${icon("chevron")} Data sets</button>${esc(dataset.name)}</span>`, esc(dataset.description || "Review imports, data quality, and forecast configuration."), `<button class="btn btn-secondary" data-action="upload">${icon("upload")} Upload new file</button><button class="btn btn-danger btn-small" data-action="delete-dataset">${icon("trash")} Delete</button>`)}
      <section class="grid-two"><article class="card"><div class="card-head"><div><h2>Dataset health</h2><p>${latest ? `${esc(latest.filename)} · uploaded ${dateFmt(latest.created_at)}` : "No imports have been added to this dataset."}</p></div><span class="status ${esc(latest?.status || dataset.status)}">${esc(statusText)}</span></div><div class="card-body"><div class="metric-row">${[
      ["Source rows", latest?.profile?.row_count ?? 0], ["Normalized rows", latest?.rows_loaded ?? 0], ["Rejected rows", latest?.rows_rejected ?? 0], ["Time coverage", latest?.period_start ? `${shortDate(latest.period_start)} – ${shortDate(latest.period_end)}` : "—"],
    ].map(([label, value]) => `<div class="metric-box"><span>${label}</span><strong style="font-size:${String(value).length > 13 ? "12px" : "18px"}">${typeof value === "number" ? fmt(value) : esc(value)}</strong></div>`).join("")}</div>${latest?.error ? `<div class="notice warning" style="margin-top:13px">${esc(latest.error)}</div>` : ""}<div class="activity-list" style="margin-top:17px">${stage("1", "Upload and inspect", "Check fields, date coverage, missingness, and duplicate rows.", !!profile)}${stage("2", "Map and normalize", "Choose the target, sales grain, timezone, and missing-period policy.", latest?.status === "ingested")}${stage("3", "Train and review", "Compare the learned model with a seasonal baseline.", !!state.models.length)}</div></div>${!latest ? `<div style="padding:0 17px 18px"><button class="btn btn-primary btn-small" data-action="upload">${icon("upload")} Upload sales file</button></div>` : ""}</article><article class="card"><div class="card-head"><div><h2>Forecast configuration</h2><p>Settings are attached to this dataset.</p></div>${icon("settings", "icon muted")}</div><div class="card-body"><div class="activity-list">${[["Measure", dataset.column_mapping?.target_kind || "Not mapped"],["Frequency", dataset.column_mapping?.frequency === "D" ? "Daily" : dataset.column_mapping?.frequency === "W" ? "Weekly" : dataset.column_mapping?.frequency === "M" ? "Monthly" : dataset.column_mapping?.frequency === "Q" ? "Quarterly" : "Not mapped"],["Timezone", dataset.column_mapping?.timezone || "Not mapped"],["Gap policy", dataset.column_mapping?.missing_period_policy === "zero" ? "Fill with zero" : dataset.column_mapping ? "Flag for review" : "Not mapped"]].map(([label,value]) => `<div class="settings-row" style="padding:7px 0"><b style="font-size:9px;color:#95a0af;font-weight:500">${label}</b><small style="margin:0;color:#526178;font-size:10px">${esc(value)}</small></div>`).join("")}</div><p class="muted" style="font-size:9px;line-height:1.6">Mapped dimensions: ${esc((dataset.column_mapping?.series_columns || []).join(", ") || "none selected")}</p></div></article></section>
      ${state.imports.length ? importsCard() : ""}${profile ? mappingCard(dataset, latest) : ""}${profile && dataset.column_mapping && latest.status !== "ingested" ? `<section class="card" style="margin-top:15px"><div class="card-head"><div><h2>Normalize sales observations</h2><p>Aggregate source rows to your configured series and time frequency, then save them to the company database.</p></div><button class="btn btn-primary btn-small" data-action="ingest" ${state.busy ? "disabled" : ""}>${state.busy ? '<span class="loading"></span> Processing' : `${icon("database")} Ingest to database`}</button></div><div class="card-body"><div class="notice ${dataset.column_mapping.missing_period_policy === "zero" ? "warning" : ""}">${dataset.column_mapping.missing_period_policy === "zero" ? "This mapping fills missing periods with zero, based on your selection." : "Missing periods will be reported and ingestion will stop until the source is corrected or a zero-sales policy is selected."}</div></div></section>` : ""}
      <section class="card" style="margin-top:15px"><div class="card-head"><div><h2>Model versions</h2><p>Candidates are evaluated and promoted explicitly.</p></div>${latest?.status === "ingested" ? `<button class="btn btn-primary btn-small" data-action="train-model" ${state.busy ? "disabled" : ""}>${state.busy ? '<span class="loading"></span> Training' : `${icon("brain")} Train candidate`}</button>` : ""}</div>${modelCards()}</section>`;
  }

  function forecastPage() {
    if (!state.datasets.length) return `${pageHeader("Forecasts", "Generate and review sales forecasts for your business.") }<div class="card">${datasetTable([])}</div>`;
    const options = state.datasets.map((dataset) => `<option value="${esc(dataset.id)}" ${state.forecastDatasetId === dataset.id ? "selected" : ""}>${esc(dataset.name)}</option>`).join("");
    const forecast = state.forecast;
    const outputs = forecast?.forecasts || [];
    const grouped = new Map();
    outputs.forEach((point) => grouped.set(point.date, (grouped.get(point.date) || 0) + Number(point.prediction)));
    const entries = [...grouped.entries()].sort(([a],[b]) => a.localeCompare(b));
    const chart = entries.length ? `<div class="chart-wrap">${forecastSvg(entries)}</div>` : `<div class="chart-empty"><div><b>Your forecast will appear here</b>Choose a dataset with ingested data, then generate a forecast.</div></div>`;
    const dimensionColumns = [...new Set(outputs.flatMap((point) => Object.keys(point).filter((key) => !["date", "prediction", "series_key"].includes(key))))].slice(0, 3);
    const forecastColumns = [...dimensionColumns, "date", "prediction"];
    const forecastTable = outputs.length ? `<article class="card table-card"><div class="card-head"><div><h2>Forecast details</h2><p>First ${Math.min(20, outputs.length)} of ${fmt(outputs.length)} series-period predictions</p></div><span class="date-pill">${icon("table")} Full file available as CSV</span></div><div class="table-scroll"><table><thead><tr>${forecastColumns.map((column) => `<th>${esc(column.replaceAll("_", " ").toUpperCase())}</th>`).join("")}</tr></thead><tbody>${outputs.slice(0,20).map((row) => `<tr>${forecastColumns.map((column) => `<td>${column === "prediction" ? fmtMetric(row[column]) : esc(column === "date" ? shortDate(row[column]) : row[column] ?? "—")}</td>`).join("")}</tr>`).join("")}</tbody></table></div></article>` : "";
    return `${pageHeader("Forecasts", "Review a baseline or promoted-model forecast across your selected sales series.", `<span class="date-pill">${icon("spark")} Forecasts use your mapped data</span>`)}
      <div class="forecast-layout"><div class="content-stack"><article class="card"><div class="card-head"><div><h2>Generate a forecast</h2><p>Choose a source and horizon. A promoted model is used by default.</p></div></div><form id="forecast-form" class="card-body"><div class="form-grid"><div class="field"><label for="forecast-dataset">Data set</label><select id="forecast-dataset" required>${options}</select></div><div class="field"><label for="forecast-horizon">Forecast horizon</label><select id="forecast-horizon"><option value="7">7 periods</option><option value="14">14 periods</option><option value="30" selected>30 periods</option><option value="60">60 periods</option><option value="90">90 periods</option></select></div><div class="field full"><span class="hint">The horizon uses the dataset’s configured daily, weekly, monthly, or quarterly frequency.</span></div></div><div class="modal-actions"><button class="btn btn-secondary" type="button" id="backtest-button">${icon("refresh")} Run baseline backtest</button><button class="btn btn-primary" type="submit">${icon("chart")} Generate forecast</button></div></form></article>
      <article class="card"><div class="card-head"><div><h2>${forecast ? esc(forecast.algorithm.replaceAll("_", " ")) : "Forecast curve"}</h2><p>${forecast ? `Run ${esc(forecast.run_id.slice(0,8))} · ${forecast.horizon} periods` : "Forecasts are grouped across series by date."}</p></div>${forecast ? `<button class="btn btn-secondary btn-small" data-action="download-forecast">${icon("download")} Download CSV</button>` : ""}</div><div class="card-body">${chart}</div></article>${forecastTable}${state.backtest ? `<article class="card"><div class="card-head"><div><h2>Seasonal-naive backtest</h2><p>Rolling-origin evaluation on the selected dataset.</p></div></div><div class="card-body"><div class="metric-row">${[["Mean MAE",state.backtest.mean_mae],["Mean RMSE",state.backtest.mean_rmse],["Mean WAPE",state.backtest.mean_wape == null ? "—" : `${(state.backtest.mean_wape * 100).toFixed(1)}%`],["Series windows",state.backtest.windows_scored]].map(([label,value])=>`<div class="metric-box"><span>${label}</span><strong>${label === "Mean WAPE" || label === "Series windows" ? (typeof value === "number" ? fmt(value) : esc(value)) : fmtMetric(value)}</strong></div>`).join("")}</div></div></article>` : ""}</div>
      <aside class="content-stack"><div class="forecast-summary"><span class="eyebrow"><span class="eyebrow-dot"></span>Forecast policy</span><h3 style="margin-top:13px">A clear comparison, every time</h3><p>The service saves forecast output with its import and model version. The seasonal baseline gives your team a reference before promoting a candidate model.</p>${forecast ? `<div class="callout-number">${fmt(outputs.length)}</div><div class="muted" style="font-size:9px">series-period predictions</div><div class="notice success" style="margin-top:17px">Generated with <b>${esc(forecast.algorithm.replaceAll("_", " "))}</b>. ${forecast.model_version_id ? "Model version recorded." : "No production model was promoted, so this is the seasonal-naive baseline."}</div>` : `<div class="notice" style="margin-top:17px">Forecasting needs a profiled, mapped, and ingested dataset. Training a candidate model is optional; the seasonal baseline is available first.</div>`}</div><article class="card"><div class="card-head"><div><h2>Model selection</h2><p>Current production model for this dataset</p></div></div><div class="card-body" id="forecast-model-summary">${selectedProductionSummary()}</div></article></aside></div>`;
  }

  function forecastSvg(entries) {
    const values = entries.map(([, value]) => value);
    const min = Math.min(0, ...values), max = Math.max(1, ...values);
    const width = 720, height = 240, left = 42, right = 12, top = 14, bottom = 27;
    const x = (i) => left + (entries.length <= 1 ? 0 : i * (width - left - right) / (entries.length - 1));
    const y = (v) => top + (max === min ? 0 : (max - v) * (height - top - bottom) / (max - min));
    const pts = entries.map(([,value],i) => `${x(i)},${y(value)}`).join(" ");
    const area = `${left},${height-bottom} ${pts} ${x(entries.length-1)},${height-bottom}`;
    const labels = [0, Math.floor((entries.length-1)/2), entries.length-1].filter((val,idx,arr)=>arr.indexOf(val)===idx);
    return `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Forecast values over time"><defs><linearGradient id="chartFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#54ba5c" stop-opacity=".22"/><stop offset="1" stop-color="#54ba5c" stop-opacity="0"/></linearGradient></defs>${[0,1,2,3].map((i)=>`<line class="chart-grid-line" x1="${left}" x2="${width-right}" y1="${top+i*(height-top-bottom)/3}" y2="${top+i*(height-top-bottom)/3}"/>`).join("")}<polygon class="chart-area" points="${area}"/><polyline class="chart-line" points="${pts}"/>${labels.map((i)=>`<text class="chart-label" x="${x(i)}" y="${height-7}" text-anchor="middle">${esc(shortDate(entries[i][0]))}</text>`).join("")}</svg>`;
  }

  function selectedProductionSummary() {
    const production = state.models.find((item) => item.status === "production");
    if (!production) return `<div class="notice">No model has been promoted for this data set. Forecasts use the seasonal-naive baseline until your team promotes a candidate.</div>`;
    return `<div class="activity-item"><span class="activity-mark">${icon("brain")}</span><span><b>Version ${fmt(production.version)} · ${esc(production.algorithm.replaceAll("_", " "))}</b><small>Validation MAE ${fmt(production.metrics?.validation?.mae)} · baseline MAE ${fmt(production.metrics?.seasonal_naive_baseline?.mae)}</small></span></div>`;
  }

  function modelsPage() {
    const options = state.datasets.map((dataset) => `<option value="${esc(dataset.id)}" ${state.modelsDatasetId === dataset.id ? "selected" : ""}>${esc(dataset.name)}</option>`).join("");
    const hasData = state.datasets.length > 0;
    return `${pageHeader("Models", "Train, compare, version, and promote models for your sales data.", hasData ? `<select id="models-dataset" class="control">${options}</select>` : "")}
      ${!hasData ? `<div class="card">${datasetTable([])}</div>` : `<section class="stat-grid">${statCard("Versions", fmt(state.models.length), "For the selected dataset", "brain")}${statCard("Production", state.models.some((m)=>m.status === "production") ? `v${fmt(state.models.find((m)=>m.status === "production").version)}` : "None", "Promoted for default forecasts", "check")}${statCard("Validation policy", "Temporal", "Chronological holdout", "calendar")}${statCard("Baseline", "Seasonal", "Reference model for comparison", "chart")}</section><article class="card table-card"><div class="card-head"><div><h2>Model registry</h2><p>Validation metrics are stored with every candidate version.</p></div><button class="btn btn-primary btn-small" data-action="train-model" ${state.busy ? "disabled" : ""}>${state.busy ? '<span class="loading"></span> Training' : `${icon("brain")} Train candidate`}</button></div>${modelCards()}</article><div class="notice" style="margin-top:13px">Promotion is a manual decision. Review validation performance and business fit before setting a candidate as the production model.</div>`}`;
  }

  function settingsPage() {
    const org = state.organization || {};
    return `${pageHeader("Settings", "Manage this company workspace and its access key.")}
      <div class="content-stack"><article class="card"><div class="card-head"><div><h2>Company workspace</h2><p>Organization identity and plan</p></div><span class="company-avatar">${esc(initials(org.name))}</span></div><div class="card-body">${[["Company",org.name],["Workspace URL name",org.slug],["Plan",org.plan],["Created",dateFmt(org.created_at)]].map(([label,value])=>`<div class="settings-row"><span><b>${label}</b><small>${label === "Workspace URL name" ? "Used as the company’s unique identifier." : ""}</small></span><span style="color:#637189;font-size:10px">${esc(value || "—")}</span></div>`).join("")}</div></article>
      <article class="card"><div class="card-head"><div><h2>API access</h2><p>Use this key to access the organization’s data through the API.</p></div><span class="status">Active session</span></div><div class="card-body"><div class="settings-row"><span><b>Current session</b><small>The full API key is not retrievable. Rotate it if you need a new one.</small></span><span style="font:10px ui-monospace,monospace;color:#617089">${esc(state.apiKey.slice(0,16))}…</span></div><div class="modal-actions"><button class="btn btn-secondary btn-small" data-action="rotate-key">${icon("refresh")} Rotate API key</button><button class="btn btn-quiet btn-small" data-action="sign-out">${icon("logout")} Sign out</button></div></div></article>
      <article class="card"><div class="card-head"><div><h2>Data and workspace</h2><p>Remove this organization and its associated datasets, imports, observations, artifacts and forecasts.</p></div></div><div class="card-body"><div class="notice warning">Organization deletion is permanent. Download any forecast exports you need first.</div><div class="modal-actions"><button class="btn btn-danger btn-small" data-action="delete-organization">${icon("trash")} Delete organization</button></div></div></article></div>`;
  }

  function renderLoadingPage(message = "Loading your workspace…") {
    return `<div class="empty-state"><span class="loading"></span><p>${esc(message)}</p></div>`;
  }

  function render() {
    if (!state.apiKey || !state.organization) {
      app.innerHTML = `${landing()}${modalMarkup()}`;
      return;
    }
    let content = renderLoadingPage();
    if (state.page === "overview") content = overviewPage(state.overviewStats);
    else if (state.page === "datasets") content = datasetsPage();
    else if (state.page === "dataset-detail") content = datasetDetailPage();
    else if (state.page === "forecasts") content = forecastPage();
    else if (state.page === "models") content = modelsPage();
    else if (state.page === "settings") content = settingsPage();
    app.innerHTML = workspaceShell(content);
  }

  async function loadOrganization() {
    const organization = await api("/api/v1/organizations/me");
    state.organization = organization;
  }

  async function loadDatasets() {
    state.datasets = await api("/api/v1/datasets");
    return state.datasets;
  }

  async function loadOverviewStats() {
    const imports = await Promise.all(state.datasets.map(async (dataset) => {
      try { return [dataset.id, await api(`/api/v1/datasets/${dataset.id}/imports`)]; }
      catch (_error) { return [dataset.id, []]; }
    }));
    const stats = { imports: {}, rows: 0, importsCount: 0 };
    for (const [datasetId, items] of imports) {
      const loaded = items.reduce((sum, item) => sum + Number(item.rows_loaded || 0), 0);
      stats.imports[datasetId] = { rows: loaded };
      stats.rows += loaded;
      stats.importsCount += items.filter((item) => new Date(item.created_at) >= new Date(new Date().getFullYear(), new Date().getMonth(), 1)).length;
    }
    state.overviewStats = stats;
  }

  async function loadDatasetDetail(id) {
    state.page = "dataset-detail";
    state.activeDataset = null;
    state.imports = [];
    state.models = [];
    history.pushState({ page: "dataset-detail", id }, "", `#/datasets/${encodeURIComponent(id)}`);
    render();
    try {
      const [dataset, imports, models] = await Promise.all([
        api(`/api/v1/datasets/${id}`), api(`/api/v1/datasets/${id}/imports`), api(`/api/v1/datasets/${id}/models`),
      ]);
      state.activeDataset = dataset;
      state.imports = imports;
      state.activeImport = imports[0] || null;
      state.models = models;
      render();
    } catch (error) { toast(error.message, true, "Could not open data set"); goTo("datasets"); }
  }

  async function loadModels(datasetId) {
    state.modelsDatasetId = datasetId;
    state.models = datasetId ? await api(`/api/v1/datasets/${datasetId}/models`) : [];
  }

  async function loadForecastContext(datasetId) {
    state.forecastDatasetId = datasetId;
    state.models = [];
    if (datasetId) {
      try { state.models = await api(`/api/v1/datasets/${datasetId}/models`); } catch (_error) {}
    }
  }

  function goTo(page, { push = true } = {}) {
    state.page = page;
    state.modal = "";
    if (push) history.pushState({ page }, "", page === "overview" ? "#" : `#/${page}`);
    render();
    if (page === "overview") loadOverviewStats().then(render).catch(() => {});
    if (page === "forecasts") {
      const id = state.forecastDatasetId || state.datasets[0]?.id;
      loadForecastContext(id).then(render).catch((error) => toast(error.message, true));
    }
    if (page === "models") {
      const id = state.modelsDatasetId || state.datasets[0]?.id;
      loadModels(id).then(render).catch((error) => toast(error.message, true));
    }
  }

  async function bootWorkspace() {
    try {
      await loadOrganization();
      await loadDatasets();
      const hash = location.hash.replace(/^#\/?/, "");
      const match = hash.match(/^datasets\/([^/]+)$/);
      if (match) return loadDatasetDetail(decodeURIComponent(match[1]));
      if (["overview", "datasets", "forecasts", "models", "settings"].includes(hash)) state.page = hash;
      if (state.page === "forecasts") await loadForecastContext(state.datasets[0]?.id);
      if (state.page === "models") await loadModels(state.datasets[0]?.id);
      render();
      if (state.page === "overview") await loadOverviewStats().then(render);
    } catch (error) {
      state.apiKey = "";
      state.organization = null;
      sessionStorage.removeItem(KEY_SLOT);
      render();
      if (error.message !== "Invalid organization API key" && !error.message.includes("X-API-Key")) toast(error.message, true, "Workspace connection failed");
    }
  }

  async function createOrganization(form) {
    const data = new FormData(form);
    const result = await api("/api/v1/organizations", { method: "POST", body: JSON.stringify({ name: data.get("name").trim(), slug: data.get("slug").trim() }) });
    state.newKey = result.api_key;
    state.apiKey = result.api_key;
    sessionStorage.setItem(KEY_SLOT, state.apiKey);
    await loadOrganization();
    await loadDatasets();
    state.page = "overview";
    state.modal = "created-key";
    render();
  }

  async function connectOrganization(form) {
    const data = new FormData(form);
    const key = String(data.get("api_key") || "").trim();
    state.apiKey = key;
    sessionStorage.setItem(KEY_SLOT, key);
    await loadOrganization();
    await loadDatasets();
    state.modal = "";
    state.page = "overview";
    history.pushState({ page: "overview" }, "", "#");
    render();
    await loadOverviewStats().then(render);
    toast(`Connected to ${state.organization.name}.`, false, "Workspace connected");
  }

  async function createDataset(form) {
    const data = new FormData(form);
    const dataset = await api("/api/v1/datasets", { method: "POST", body: JSON.stringify({ name: data.get("name").trim(), description: data.get("description").trim() || null }) });
    const file = data.get("file");
    state.modal = "";
    await loadDatasets();
    if (file && file.size) {
      await uploadAndProfile(dataset.id, file);
    } else {
      await loadDatasetDetail(dataset.id);
      toast("Dataset created. Upload a sales export to continue.", false, "Data set ready");
    }
  }

  async function uploadAndProfile(datasetId, file) {
    state.busy = true;
    render();
    try {
      const form = new FormData(); form.append("file", file);
      const imported = await api(`/api/v1/datasets/${datasetId}/uploads`, { method: "POST", body: form });
      toast("File uploaded. The profile is being calculated.", false, "Import received");
      await runJob(`/api/v1/datasets/${datasetId}/imports/${imported.import_id}/profile/jobs`, { method: "POST" });
      state.busy = false;
      await loadDatasets();
      await loadDatasetDetail(datasetId);
      toast("Review the profile and map your date, measure, and series fields.", false, "Data profile ready");
    } catch (error) {
      state.busy = false;
      render();
      toast(error.message, true, "Upload or profiling failed");
    }
  }

  function multiValues(id) { return [...(document.getElementById(id)?.selectedOptions || [])].map((option) => option.value); }

  async function saveMapping(form) {
    const payload = {
      date_column: document.getElementById("map-date").value,
      target_column: document.getElementById("map-target").value,
      series_columns: multiValues("map-series"),
      dimension_columns: multiValues("map-dimensions"),
      frequency: document.getElementById("map-frequency").value,
      timezone: document.getElementById("map-timezone").value.trim(),
      missing_period_policy: document.getElementById("map-missing").value,
      target_kind: document.getElementById("map-target-kind").value,
    };
    await api(`/api/v1/datasets/${state.activeDataset.id}/mapping`, { method: "PATCH", body: JSON.stringify(payload) });
    await loadDatasetDetail(state.activeDataset.id);
    toast("Mapping saved. Ingest the import to normalize your sales data.", false, "Configuration saved");
  }

  async function ingestActiveDataset() {
    state.busy = true; render();
    try {
      const result = await runJob(`/api/v1/datasets/${state.activeDataset.id}/imports/${state.activeImport.id}/ingest/jobs`, { method: "POST" });
      state.busy = false;
      await loadDatasets(); await loadDatasetDetail(state.activeDataset.id);
      toast(`${fmt(result.rows_loaded)} observations normalized; ${fmt(result.rows_rejected || 0)} source rows rejected.`, false, "Ingestion complete");
    } catch (error) {
      state.busy = false; render(); toast(error.message, true, "Ingestion needs attention");
    }
  }

  async function trainActiveModel() {
    const dataset = state.page === "dataset-detail" ? state.activeDataset : state.datasets.find((item) => item.id === state.modelsDatasetId);
    if (!dataset) return;
    state.busy = true; render();
    try {
      const version = await runJob(`/api/v1/datasets/${dataset.id}/models/train/jobs`, { method: "POST", body: JSON.stringify({ validation_fraction: 0.2 }) });
      state.busy = false;
      if (state.page === "dataset-detail") await loadDatasetDetail(dataset.id);
      else { await loadModels(dataset.id); render(); }
      const improved = version.metrics?.beats_seasonal_naive_on_validation_mae;
      toast(improved ? "The candidate beat seasonal naive on validation MAE. Review it before promotion." : "The candidate was saved. Compare its validation results with the seasonal baseline.", false, `Model v${version.version} trained`);
    } catch (error) {
      state.busy = false; render(); toast(error.message, true, "Training failed");
    }
  }

  async function promoteModel(id) {
    const datasetId = state.page === "dataset-detail" ? state.activeDataset?.id : state.modelsDatasetId;
    if (!datasetId || !window.confirm("Promote this candidate? New forecasts will use it by default.")) return;
    try {
      await api(`/api/v1/datasets/${datasetId}/models/${id}/promote`, { method: "POST" });
      if (state.page === "dataset-detail") await loadDatasetDetail(datasetId);
      else { await loadModels(datasetId); render(); }
      toast("The selected model is now the default for this dataset.", false, "Model promoted");
    } catch (error) { toast(error.message, true, "Promotion failed"); }
  }

  async function generateForecast(form) {
    const datasetId = document.getElementById("forecast-dataset").value;
    state.forecastDatasetId = datasetId;
    const response = await api(`/api/v1/datasets/${datasetId}/forecast`, { method: "POST", body: JSON.stringify({ horizon: Number(document.getElementById("forecast-horizon").value) }) });
    state.forecast = response;
    state.backtest = null;
    await loadForecastContext(datasetId);
    render();
    toast(`${fmt(response.forecasts.length)} predictions generated.`, false, "Forecast saved");
  }

  async function runBacktest() {
    const datasetId = document.getElementById("forecast-dataset").value;
    state.forecastDatasetId = datasetId;
    const horizon = Number(document.getElementById("forecast-horizon").value);
    try {
      const result = await api(`/api/v1/datasets/${datasetId}/backtest`, { method: "POST", body: JSON.stringify({ horizon, windows: 3 }) });
      state.backtest = result.backtest; render();
      toast("Rolling-origin baseline metrics are ready.", false, "Backtest complete");
    } catch (error) { toast(error.message, true, "Backtest unavailable"); }
  }

  function downloadForecast() {
    if (!state.forecast?.forecasts?.length) return;
    const columns = [...new Set(state.forecast.forecasts.flatMap((row) => Object.keys(row)))];
    const quote = (value) => `"${String(value ?? "").replaceAll('"', '""')}"`;
    const csv = [columns.map(quote).join(","), ...state.forecast.forecasts.map((row) => columns.map((column) => quote(row[column])).join(","))].join("\r\n");
    const link = document.createElement("a"); link.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" })); link.download = `foregrid-forecast-${new Date().toISOString().slice(0,10)}.csv`; link.click(); URL.revokeObjectURL(link.href);
  }

  async function deleteDataset() {
    if (!state.activeDataset || !window.confirm(`Delete “${state.activeDataset.name}” and all of its imports, observations, models, and forecasts?`)) return;
    try { await api(`/api/v1/datasets/${state.activeDataset.id}`, { method: "DELETE" }); await loadDatasets(); state.activeDataset = null; goTo("datasets"); toast("The dataset and associated data were deleted.", false, "Data set deleted"); }
    catch (error) { toast(error.message, true, "Could not delete data set"); }
  }

  async function rotateKey() {
    if (!window.confirm("Rotate the company API key? The current key will stop working immediately.")) return;
    try {
      const result = await api("/api/v1/organizations/me/api-key/rotate", { method: "POST" });
      state.apiKey = result.api_key; sessionStorage.setItem(KEY_SLOT, result.api_key); state.newKey = result.api_key; state.modal = "created-key"; render();
    } catch (error) { toast(error.message, true, "Could not rotate key"); }
  }

  async function deleteOrganization() {
    const name = state.organization?.name;
    if (!window.confirm(`Permanently delete ${name}, all its datasets, uploaded files, observations and models? This cannot be undone.`)) return;
    try { await api("/api/v1/organizations/me", { method: "DELETE" }); sessionStorage.removeItem(KEY_SLOT); state.apiKey = ""; state.organization = null; state.datasets = []; state.modal = ""; render(); toast("Organization and linked data deleted.", false, "Workspace deleted"); }
    catch (error) { toast(error.message, true, "Could not delete organization"); }
  }

  function signOut() {
    sessionStorage.removeItem(KEY_SLOT); state.apiKey = ""; state.organization = null; state.datasets = []; state.models = []; state.modal = ""; state.page = "overview"; history.pushState({}, "", "#home"); render();
  }

  async function handleSubmit(event) {
    const form = event.target;
    if (!(form instanceof HTMLFormElement)) return;
    const actions = {
      "signup-form": createOrganization,
      "connect-form": connectOrganization,
      "dataset-form": createDataset,
      "upload-form": async (target) => { const file = new FormData(target).get("file"); state.modal = ""; await uploadAndProfile(state.activeDataset.id, file); },
      "mapping-form": saveMapping,
      "forecast-form": generateForecast,
    };
    const handler = actions[form.id];
    if (!handler) return;
    event.preventDefault();
    const button = form.querySelector('button[type="submit"]');
    const old = button?.innerHTML;
    if (button) { button.disabled = true; button.innerHTML = '<span class="loading"></span> Working'; }
    try { await handler(form); }
    catch (error) { toast(error.message, true, form.id === "signup-form" ? "Could not create workspace" : "Something needs attention"); }
    finally { if (button && button.isConnected) { button.disabled = false; button.innerHTML = old; } }
  }

  app.addEventListener("submit", handleSubmit);
  app.addEventListener("input", (event) => {
    if (event.target.id === "global-search") { state.search = event.target.value; const start = event.target.selectionStart; render(); const input = document.getElementById("global-search"); input?.focus(); input?.setSelectionRange(start, start); }
    if (event.target.id === "organization-name") {
      const slug = event.target.value.trim().toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
      const target = document.getElementById("organization-slug"); if (target && !target.dataset.edited) target.value = slug;
    }
    if (event.target.id === "organization-slug") event.target.dataset.edited = "true";
  });
  app.addEventListener("change", async (event) => {
    if (event.target.id === "models-dataset") { await loadModels(event.target.value); render(); }
    if (event.target.id === "forecast-dataset") { await loadForecastContext(event.target.value); render(); }
  });
  app.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-action]");
    if (!button) return;
    const action = button.dataset.action;
    if (action === "signup") return showSignupModal();
    if (action === "connect") return showConnectModal();
    if (action === "close-modal") { if (state.modal === "created-key") return; state.modal = ""; render(); return; }
    if (action === "backdrop" && event.target === button) { if (state.modal === "created-key") return; state.modal = ""; render(); return; }
    if (action === "created-key") return;
    if (action === "copy-key") { try { await navigator.clipboard.writeText(state.newKey || ""); toast("API key copied to clipboard.", false, "Copied"); } catch (_error) { toast("Select and copy the key shown above.", true); } return; }
    if (action === "enter-workspace") { state.modal = ""; state.newKey = ""; goTo("overview"); return; }
    if (action === "navigate") { const page = button.dataset.page; document.getElementById("sidebar")?.classList.remove("open"); document.getElementById("nav-overlay")?.classList.remove("show"); goTo(page); return; }
    if (action === "open-dataset") { await loadDatasetDetail(button.dataset.id); return; }
    if (action === "create-dataset") { state.modal = "create-dataset"; render(); document.getElementById("dataset-name")?.focus(); return; }
    if (action === "upload") { state.modal = "upload"; render(); return; }
    if (action === "ingest") return ingestActiveDataset();
    if (action === "train-model") return trainActiveModel();
    if (action === "promote-model") return promoteModel(button.dataset.modelId);
    if (action === "download-forecast") return downloadForecast();
    if (action === "delete-dataset") return deleteDataset();
    if (action === "rotate-key") return rotateKey();
    if (action === "delete-organization") return deleteOrganization();
    if (action === "sign-out") return signOut();
    if (action === "open-nav") { document.getElementById("sidebar")?.classList.add("open"); document.getElementById("nav-overlay")?.classList.add("show"); return; }
    if (action === "close-nav") { document.getElementById("sidebar")?.classList.remove("open"); document.getElementById("nav-overlay")?.classList.remove("show"); return; }
  });
  app.addEventListener("click", (event) => { if (event.target.closest("#backtest-button")) runBacktest(); });
  window.addEventListener("popstate", () => {
    const hash = location.hash.replace(/^#\/?/, "");
    const match = hash.match(/^datasets\/([^/]+)$/);
    if (match && state.apiKey) loadDatasetDetail(decodeURIComponent(match[1]));
    else if (["overview", "datasets", "forecasts", "models", "settings"].includes(hash)) goTo(hash, { push: false });
    else if (state.apiKey) goTo("overview", { push: false }); else render();
  });
  window.addEventListener("keydown", (event) => {
    if (event.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName) && state.apiKey) { event.preventDefault(); document.getElementById("global-search")?.focus(); }
    if (event.key === "Escape" && state.modal && state.modal !== "created-key") { state.modal = ""; render(); }
  });

  if (state.apiKey) bootWorkspace(); else render();
})();
