(() => {
  "use strict";
  const byId = id => document.getElementById(id);
  const model = JSON.parse(byId("model-data").textContent);
  const form = byId("assessment-form");
  const queueForm = byId("queue-form");
  const owners = ["Coordinator A", "Coordinator B", "Coordinator C"];
  const QUESTIONS = ["age", "stay", "coverage", "prior", "conditions", "social", "destination", "followup"];
  const NAMES = {
    age: "age", stay: "days in hospital", coverage: "insurance", prior: "past hospital stay", conditions: "conditions",
    social: "social concerns", destination: "going to", followup: "follow-up appointment", comorbidity: "Elixhauser score", svi: "SVI",
  };
  const COVERAGE = { medicare: "Medicare", medicaid: "Medicaid", dual: "Medicare + Medicaid", other: "Other / none" };
  const DESTINATION = { Home: "Home", "Home with HHA": "Home with home health", SNF: "SNF", "Rehab Facility": "Rehab", Hospice: "Hospice" };
  const STATUS = { Pending: "Not contacted", Attempted: "Tried, not reached", Reached: "Reached" };
  const METHOD_LABEL = { Phone: "Phone", "Text message": "Text", "Home visit": "Visit", "Video visit": "Video" };
  const PAGES = {
    assess: { title: "New discharge", sub: "Answer eight questions to see readmission risk." },
    queue: { title: "Follow-up list", sub: "Reach patients after discharge and track each contact." },
    review: { title: "Model & results", sub: "For supervisors, quality staff and anyone evaluating this demo." },
  };
  const DEMENTIA_IN_SCORE = Workflow.modelUses(model, "dementia");
  const start = Date.UTC(2026, 11, 3, 15);
  const fmt = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  const examples = {
    high: { age: 78, stay: 1, coverage: "dual", prior: "yes", conditions: ["chf", "kidney"], social: "yes", destination: "Home", followup: "no" },
    moderate: { age: 79, stay: 3, coverage: "medicare", prior: "yes", conditions: ["chf", "dementia"], social: "no", destination: "SNF", followup: "no" },
    low: { age: 58, stay: 4, coverage: "medicare", prior: "no", conditions: ["lung"], social: "no", destination: "Home with HHA", followup: "yes" },
  };
  const reasons = {
    prior_admission: () => "Hospital stay in the past year",
    dual_eligible: () => "Has both Medicare and Medicaid",
    high_comorbidity: () => "Serious chronic conditions",
    home_without_hha: () => "Going home without home health",
    no_followup: () => "No follow-up appointment yet",
    short_stay: () => "Short stay (under 2 days)",
    age_over_75: () => "Over 75",
    high_svi: input => Workflow.usesCodedSvi(input) ? "High community vulnerability (SVI)" : "Social concerns at home",
    snf_or_rehab: () => "Going to SNF or rehab",
    dementia: () => "Dementia or memory problems",
  };
  const actions = {
    no_followup: "Book a follow-up visit before the patient leaves.",
    prior_admission: "Ask what led to the last hospital stay and review warning signs.",
    home_without_hha: "Check whether home health or caregiver help is needed.",
    high_comorbidity: "Reconcile medications.",
    high_svi: "Refer to social work.",
    dual_eligible: "Check Medicaid benefits such as transport and home care.",
    age_over_75: "Confirm a caregiver or contact person.",
    short_stay: "Confirm the patient understood the discharge instructions.",
  };
  const DEMENTIA_STEPS = [
    "Check whether a caregiver is available and authorized to participate.",
    "Confirm who manages medications at home.",
  ];
  /* ---------- Icons ---------- */
  const PATHS = {
    cross: '<path d="M12 5v14M5 12h14"/>',
    "plus-circle": '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>',
    list: '<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/>',
    chart: '<path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    back: '<path d="M19 12H5M12 19l-7-7 7-7"/>',
    reset: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/>',
    check: '<path d="M20 6L9 17l-5-5"/>',
    chevron: '<path d="M9 6l6 6-6 6"/>',
    "arrow-right": '<path d="M5 12h14M13 5l7 7-7 7"/>',
    "arrow-up": '<path d="M7 17L17 7M8 7h9v9"/>',
    "square-check": '<rect x="3" y="3" width="18" height="18" rx="5"/><path d="M8 12l3 3 5-6"/>',
    phone: '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.9.7 2.8a2 2 0 0 1-.5 2.1L8 9.9a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2z"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><path d="M16 4.5a3.5 3.5 0 0 1 0 7M18 14a6.5 6.5 0 0 1 3.5 6"/>',
    calendar: '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M16 3v4M8 3v4M3 10h18"/>',
    home: '<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/>',
    alert: '<circle cx="12" cy="12" r="9"/><path d="M12 8v4M12 16h.01"/>',
    lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    trash: '<path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14"/>',
    inbox: '<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.5 5h13L22 12v6a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-6z"/>',
    download: '<path d="M12 3v12M7 10l5 5 5-5M5 21h14"/>',
    upload: '<path d="M12 15V3M7 8l5-5 5 5M5 21h14"/>',
    target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
    flag: '<path d="M4 21V4h13l-2 4 2 4H4"/>',
    heart: '<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21l7.8-7.5 1-1.1a5.5 5.5 0 0 0 0-7.8z"/>',
  };
  const icon = name => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true" focusable="false">${PATHS[name] ?? ""}</svg>`;
  document.querySelectorAll("[data-icon]").forEach(el => { el.outerHTML = icon(el.dataset.icon); });
  let state, pending, selectedId, dirty = false, customHours = false, customReason = false, filter = "open", lastPage = "assess";
  const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const date = v => v === null || v === undefined ? "—" : fmt.format(v);
  const span = ms => { const h = Math.round(Math.abs(ms) / Workflow.hour); return h < 48 ? h + " h" : Math.round(h / 24) + " days"; };
  const ratio = (n, d) => d ? `${n} of ${d} <span class="muted">· ${Math.round(100 * n / d)}%</span>` : "—";
  const riskChip = band => `<span class="chip risk-${band.toLowerCase()}">${band} risk</span>`;
  const dementiaChip = input => Workflow.hasDementia(input) ? `<span class="chip flag">Dementia</span>` : "";
  let toastTimer;
  function say(message, warn = false) {
    const el = byId("feedback");
    el.innerHTML = `${icon(warn ? "alert" : "check")}<span>${esc(message)}</span>`;
    el.classList.toggle("warn", warn);
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 3500);
  }
  // Two-step confirm that works where browser dialogs are blocked (SharePoint/Teams previews).
  function armed(button, label, original) {
    if (button.dataset.armed === "1") return true;
    button.dataset.armed = "1";
    button.classList.add("armed");
    const keep = button.innerHTML;
    button.innerHTML = label;
    setTimeout(() => { if (button.isConnected && button.dataset.armed === "1") { button.dataset.armed = ""; button.classList.remove("armed"); button.innerHTML = original ?? keep; } }, 4000);
    return false;
  }
  /* ---------- Fixed header ---------- */
  const topbar = byId("topbar");
  // Visible header height: the faded strip (negative bottom margin) doesn't count.
  const setHeadHeight = () => {
    const fade = parseFloat(getComputedStyle(topbar).marginBottom) || 0;
    document.documentElement.style.setProperty("--head-h", Math.round(topbar.offsetHeight + fade) + "px");
    document.documentElement.style.setProperty("--fade-h", Math.round(-fade) + "px");
  };
  // Two thresholds so the header can't flicker between sizes near the top of the page.
  const onScroll = () => {
    const isCondensed = topbar.classList.contains("condensed");
    // Pages that barely scroll stay full size, so shrinking can't bounce them back to the top.
    const room = document.documentElement.scrollHeight - window.innerHeight;
    const condensed = room > 120 && (isCondensed ? window.scrollY > 4 : window.scrollY > 24);
    if (topbar.classList.contains("condensed") !== condensed) { topbar.classList.toggle("condensed", condensed); setHeadHeight(); }
  };
  window.addEventListener("scroll", onScroll, { passive: true });
  if ("ResizeObserver" in window) new ResizeObserver(setHeadHeight).observe(topbar);
  window.addEventListener("resize", setHeadHeight);
  /* ---------- Simulated-time help ---------- */
  const helpBtn = byId("clock-help");
  const tip = byId("clock-tip");
  const setTip = open => { tip.hidden = !open; helpBtn.setAttribute("aria-expanded", String(open)); };
  helpBtn.addEventListener("click", e => { e.stopPropagation(); setTip(tip.hidden); });
  document.addEventListener("click", e => { if (!tip.hidden && !tip.contains(e.target)) setTip(false); });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && !tip.hidden) { setTip(false); helpBtn.focus(); } });
  /* ---------- Conditions ---------- */
  const tile = ([key, c]) => `<label class="tile"><input type="checkbox" name="conditions" value="${key}"><span class="box">${icon("check")}</span><span>${esc(c.label)}</span></label>`;
  const dementiaTile = `<label class="tile flag"><input type="checkbox" name="conditions" value="dementia" id="dementia"><span class="box">${icon("check")}</span>`
    + `<span>Dementia or memory problems<small>${DEMENTIA_IN_SCORE ? "Part of the score" : "Adds caregiver steps"}</small></span></label>`;
  const entries = Object.entries(Workflow.CONDITIONS);
  byId("conditions-common").innerHTML = dementiaTile + entries.filter(([, c]) => c.common).map(tile).join("");
  byId("conditions-more").innerHTML = entries.filter(([, c]) => !c.common).map(tile).join("");
  const conditionInputs = () => [...form.querySelectorAll("input[name=conditions]")];
  const noConditions = byId("no-conditions");
  const dementiaInput = byId("dementia");
  /* ---------- New discharge ---------- */
  function readForm() {
    const data = new FormData(form);
    const values = {};
    const missing = [];
    const invalid = [];
    for (const name of ["age", "stay", "comorbidity", "svi"]) {
      const el = form.elements[name];
      const bad = el.value !== "" && !el.checkValidity();
      el.setAttribute("aria-invalid", String(bad));
      if (bad) invalid.push(name);
      else if (el.value !== "") values[name] = Number(el.value);
    }
    for (const name of ["coverage", "prior", "social", "destination", "followup"]) {
      if (data.get(name)) values[name] = data.get(name);
    }
    values.conditions = data.getAll("conditions");
    values.dementia = dementiaInput.checked ? "yes" : "no";
    const codedComorbidity = typeof values.comorbidity === "number";
    const codedSvi = typeof values.svi === "number";
    const scoredConditions = values.conditions.filter(c => c !== "dementia");
    for (const q of QUESTIONS) {
      if (q === "conditions") { if (!codedComorbidity && !values.conditions.length && !noConditions.checked) missing.push(q); }
      else if (q === "social") { if (!codedSvi && !values.social) missing.push(q); }
      else if (values[q] === undefined && !invalid.includes(q)) missing.push(q);
    }
    if (codedComorbidity) delete values.conditions;
    else values.conditions = scoredConditions;
    if (codedSvi) delete values.social;
    return { values, missing, invalid, codedComorbidity, codedSvi };
  }
  function update() {
    const { values, missing, invalid, codedComorbidity, codedSvi } = readForm();
    // A coded Elixhauser score replaces the checklist, but dementia stays available.
    conditionInputs().forEach(el => { el.disabled = codedComorbidity && el !== dementiaInput; });
    noConditions.disabled = codedComorbidity;
    form.querySelectorAll("input[name=social]").forEach(el => { el.disabled = codedSvi; });
    const total = QUESTIONS.length;
    const answered = total - missing.length - invalid.filter(n => QUESTIONS.includes(n)).length;
    const complete = !missing.length && !invalid.length;
    byId("progress-text").textContent = complete ? "All 8 answered" : `${answered} of ${total} answered`;
    byId("progress-fill").style.width = `${100 * answered / total}%`;
    byId("progress-fill").parentElement.classList.toggle("done", complete);
    byId("ring").style.setProperty("--p", answered / total);
    byId("ring-text").textContent = `${answered}/${total}`;
    const mini = byId("mini-risk");
    byId("jump-result").hidden = !complete;
    if (!complete) {
      pending = null;
      mini.hidden = true;
      byId("result").dataset.risk = "";
      byId("result-body").hidden = true;
      byId("assessment-placeholder").hidden = false;
      const parts = [];
      if (invalid.length) parts.push("Check " + invalid.map(n => NAMES[n]).join(", ") + ".");
      if (missing.length && answered) parts.push("Still needed: " + missing.map(n => NAMES[n]).join(", ") + ".");
      byId("missing-list").textContent = parts.join(" ");
      return;
    }
    show(values);
  }
  function show(input) {
    const a = Workflow.assessment(model, input);
    pending = { input, assessment: a };
    const band = a.band.toLowerCase();
    const hours = Workflow.suggestedHours(a.band);
    const dementia = Workflow.hasDementia(input);
    const mini = byId("mini-risk");
    mini.textContent = `${a.band} risk`;
    mini.className = `mini-risk ${band}`;
    mini.hidden = false;
    byId("result").dataset.risk = band;
    byId("band").textContent = a.band;
    byId("band-sub").textContent = `Suggested outreach within ${hours} hours of discharge`;
    byId("meter").querySelectorAll("span").forEach(s => s.classList.toggle("on", s.dataset.band === band));
    const active = model.features.map((name, i) => ({ name, on: a.indicators[i], c: a.contributions[i] }))
      .filter(d => d.on && d.c > 0.04).sort((x, y) => y.c - x.c);
    let reasonHtml = active.slice(0, 3).map(d => `<li>${icon("arrow-up")}<span>${esc(reasons[d.name](input))}</span></li>`).join("");
    if (dementia && !DEMENTIA_IN_SCORE) {
      reasonHtml += `<li class="info">${icon("info")}<span>Dementia noted<small>Not part of the score yet. It adds caregiver steps below.</small></span></li>`;
    }
    byId("drivers").innerHTML = reasonHtml || `<li class="none">${icon("check")}<span>No leading factors to display for this example</span></li>`;
    const steps = [];
    if (input.destination === "Hospice") steps.push("Check with the hospice team before routine follow-up.");
    if (dementia) steps.push(...DEMENTIA_STEPS);
    active.forEach(d => { if (actions[d.name] && steps.length < 2 && !steps.includes(actions[d.name])) steps.push(actions[d.name]); });
    const shown = steps.slice(0, 3);
    if (input.destination !== "Hospice") shown.push("Confirm how the patient prefers to be contacted.");
    byId("next-steps").innerHTML = shown.map(s => `<li>${icon("square-check")}<span>${esc(s)}</span></li>`).join("");
    if (!customHours) queueForm.elements.hours.value = String(hours);
    if (!customReason) {
      queueForm.elements.gap.value = input.followup === "no" ? "Book follow-up appointment"
        : Workflow.comorbidityScore(input) > 5 ? "Review medications" : "Post-discharge check-in call";
    }
    updateTarget();
    byId("assessment-placeholder").hidden = true;
    byId("result-body").hidden = false;
  }
  function updateTarget() {
    if (!pending) return;
    const suggested = Workflow.suggestedHours(pending.assessment.band);
    const chosen = Number(queueForm.elements.hours.value);
    byId("target-note").textContent = chosen === suggested ? "Using the suggested outreach target." :
      "Custom target of " + chosen + " hours. Suggested target is " + suggested + " hours.";
  }
  function afterReset() {
    queueForm.reset();
    customHours = customReason = false;
    byId("sample-select").value = "";
    byId("more-conditions").open = false;
    byId("coded").open = false;
    form.querySelectorAll("[aria-invalid]").forEach(el => el.removeAttribute("aria-invalid"));
    update();
    byId("missing-list").textContent = "";
  }
  function clearForm() { form.reset(); afterReset(); }
  byId("guide-open").addEventListener("click", () => byId("quick-guide").showModal());
  byId("start-example").addEventListener("click", () => {
    byId("quick-guide").close();
    showPage("assess");
    loadExample("high");
    byId("sample-select").focus({preventScroll:true});
  });
  function loadExample(key) {
    const ex = examples[key];
    if (!ex) { clearForm(); return; }
    form.reset();
    afterReset();
    queueForm.elements.referral.checked = key === "high";
    for (const [name, value] of Object.entries(ex)) {
      if (name === "conditions") conditionInputs().forEach(el => { el.checked = value.includes(el.value); });
      else form.elements[name].value = value;
    }
    noConditions.checked = !ex.conditions.length;
    customHours = customReason = false;
    byId("sample-select").value = key;
    byId("result").scrollTop = 0;
    update();
  }
  /* ---------- State ---------- */
  function seed(id, hoursAgo, input, gap, owner, event) {
    const discharge = start - hoursAgo * Workflow.hour;
    const assessment = Workflow.assessment(model,input);
    return {
      id, discharge, input, gap, owner, due: discharge + Workflow.suggestedHours(assessment.band) * Workflow.hour, outcome: null,
      assessment,
      events: event ? [{ type: event, when: discharge + 14 * Workflow.hour, owner, method: "Phone", note: "" }] : [],
    };
  }
  function reset() {
    byId("case-detail").replaceChildren();
    state = {
      now: start, nextId: 104,
      cases: [
        seed("CT-101", 52, { ...examples.high, dementia: "no" }, "Book follow-up appointment", "", null),
        seed("CT-102", 26, { ...examples.moderate, dementia: "yes" },
          "Complete handoff to care team", owners[0], "attempt"),
        seed("CT-103", 80, { ...examples.low, dementia: "no" }, "Post-discharge check-in call", owners[1], "reached"),
      ],
    };
    const [first, second, third] = state.cases;
    first.referral = Workflow.newReferral(first, first.discharge);
    second.referral = Workflow.newReferral(second, second.discharge);
    second.referral.service = "Rehabilitation";
    third.referral = Workflow.newReferral(third, third.discharge);
    for (let i=0; i<4; i++) Workflow.setReferralStep(third.referral,i,true,third.discharge + (15+i)*Workflow.hour);
    byId("case-sort").value = "due";
    selectedId = "CT-101";
    filter = "open";
    clearForm();
    dirty = false;
    render();
  }
  /* ---------- Navigation ---------- */
  const tabs = [...document.querySelectorAll("[role=tab]")];
  function showPage(page, focus = true) {
    for (const id of Object.keys(PAGES)) byId(id).hidden = id !== page;
    if (page !== "review") lastPage = page;
    tabs.forEach(tab => {
      const on = tab.dataset.page === page;
      tab.setAttribute("aria-selected", String(on));
      tab.tabIndex = on ? 0 : -1;
    });
    byId("open-review").setAttribute("aria-current", page === "review" ? "page" : "false");
    byId("page-title").textContent = PAGES[page].title;
    byId("page-sub").textContent = PAGES[page].sub;
    byId("back").hidden = page !== "review";
    byId("assess-toolbar").hidden = page !== "assess";
    byId("clock-controls").hidden = page === "assess";
    setTip(false);
    if (focus) { window.scrollTo(0, 0); byId("page-title").focus({ preventScroll: true }); }
    onScroll();
    setHeadHeight();
  }
  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => showPage(tab.dataset.page));
    tab.addEventListener("keydown", e => {
      const step = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
      if (!step) return;
      e.preventDefault();
      const next = tabs[(i + step + tabs.length) % tabs.length];
      next.focus();
      showPage(next.dataset.page, false);
    });
  });
  /* ---------- Follow-up list ---------- */
  function dueInfo(item) {
    if (Workflow.status(item) === "Reached") return { text: Workflow.reachedAt(item) <= item.due ? "On time" : "Reached late", cls: "" };
    const diff = item.due - state.now;
    if (diff === 0) return { text: "Due now", cls: "soon" };
    if (diff < 0) return { text: `Overdue by ${span(diff)}`, cls: "late" };
    return { text: `Due in ${span(diff)}`, cls: diff <= 6 * Workflow.hour ? "soon" : "" };
  }
  function statusChip(item) {
    if (Workflow.isOverdue(item, state.now)) return `<span class="chip st-overdue">Overdue</span>`;
    const s = Workflow.status(item);
    return `<span class="chip st-${s.toLowerCase()}">${STATUS[s]}</span>`;
  }
  function visible() {
    const match = {
      all: () => true,
      open: i => Workflow.status(i) !== "Reached",
      referrals: Workflow.referralOpen,
      late: i => Workflow.isOverdue(i, state.now),
      reached: i => Workflow.status(i) === "Reached",
    }[filter];
    const sort = byId("case-sort").value;
    return state.cases.filter(match).sort((a, b) => sort === "risk" ? b.assessment.score - a.assessment.score : a.due - b.due);
  }
  function renderStats() {
    const m = Workflow.queueMeasures(state.cases, state.now);
    const tiles = [
      ["To contact", m.awaiting, "users", "blue"],
      ["Overdue", m.overdue, "alert", m.overdue ? "red" : "grey"],
      ["Reached", m.reached, "check", "green"],
      ["First attempt on time", m.closed ? Math.round(100 * m.onTime / m.closed) + "%" : "—", "clock", "violet"],
      ["Reached on time", m.closed ? Math.round(100 * m.reachedOnTime / m.closed) + "%" : "—", "check", "green"],
      ["Open referrals", state.cases.filter(Workflow.referralOpen).length, "list", "blue"],
    ];
    byId("metrics").innerHTML = tiles.map(([label, value, ic, tone]) =>
      `<div class="card stat tone-${tone}"><span class="stat-ic">${icon(ic)}</span><div><strong>${value}</strong><span>${label}</span></div></div>`).join("");
  }
  function renderList() {
    document.querySelectorAll("[data-filter]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.filter === filter)));
    const rows = visible();
    const previous = byId("detail-title")?.textContent;
    const selected = rows.find(i => i.id === selectedId) ?? rows[0];
    selectedId = selected?.id;
    byId("list-count").textContent = `${rows.length} ${rows.length === 1 ? "patient" : "patients"}`;
    byId("case-list").innerHTML = rows.map(item => {
      const band = item.assessment.band;
      const due = dueInfo(item);
      return `<li><button type="button" class="case" data-case="${esc(item.id)}" aria-current="${item === selected}">
        <span class="case-bar ${band.toLowerCase()}" aria-hidden="true"></span>
        <span class="case-main">
          <span class="case-top"><strong>${esc(item.id)}</strong>${riskChip(band)}${dementiaChip(item.input)}</span>
          <span class="case-reason">${esc(item.gap)}</span>
          ${item.referral ? `<span class="case-ref">Referral · ${Workflow.referralStatus(item.referral)}${Workflow.referralOpen(item) && item.referral.due < state.now ? " · Overdue" : ""}</span>` : ""}
          <span class="case-owner">${icon("user")}${esc(item.owner || "Unassigned")}</span>
        </span>
        <span class="case-side">${statusChip(item)}<span class="due ${due.cls}">${icon("clock")}${esc(due.text)}</span></span>
      </button></li>`;
    }).join("") || `<li class="empty">${icon("inbox")}<strong>No patients here</strong><span>Try another filter, or add a new discharge.</span></li>`;
    if (previous !== selectedId) byId("case-detail").scrollTop = 0;
    renderCase(selected);
  }
  function referralPanel(item) {
    const r = item.referral;
    if (!r) return `<button id="start-referral" class="btn secondary" type="button">${icon("plus-circle")} Start referral checklist</button>`;
    const open = Workflow.referralOpen(item);
    const late = open && r.due < state.now;
    const count = r.steps.length;
    const options = (choices, value) => choices.map(s => `<option ${s === value ? "selected" : ""}>${s}</option>`).join("");
    return `<section class="ref-panel" aria-labelledby="ref-title">
      <div class="ref-title"><h3 id="ref-title">Referral checklist <small>${esc(item.id)}</small></h3><strong>${count} / ${Workflow.REFERRAL_STEPS.length}</strong></div>
      <div class="ref-meter"><span style="width:${100 * count / Workflow.REFERRAL_STEPS.length}%"></span></div>
      <p class="ref-state ${late ? "late" : ""}" role="status">${Workflow.referralStatus(r)}${open ? (late ? " · Overdue since " : r.due === state.now ? " · Due now · " : " · Due ") + date(r.due) : " · " + date(r.steps.at(-1).when)}</p>
      <p class="hint">Mark each simulated step in order. No documents or messages are sent.</p>
      <div class="grid2">
        <div class="field"><label for="ref-service">Refer to</label><select id="ref-service" ${count ? "disabled" : ""}>${options(Workflow.SERVICES,r.service)}</select></div>
        <div class="field"><label for="ref-owner">Referral owner</label><select id="ref-owner" ${!open ? "disabled" : ""}><option value="" ${count ? "disabled" : ""}>Unassigned</option>${options(owners,r.owner)}</select></div>
      </div>
      <label for="ref-due">Complete within</label>
      <select id="ref-due" ${count ? "disabled" : ""}>${[1,2,3,7].map(days => `<option value="${days}" ${r.due === r.started + days * Workflow.day ? "selected" : ""}>${days} day${days === 1 ? "" : "s"} from referral start</option>`).join("")}</select>
      <div class="ref-steps">${Workflow.REFERRAL_STEPS.map((label,i) => {
        const step = r.steps[i];
        const enabled = r.owner && (i === count || i === count - 1);
        return `<label class="ref-item ${step ? "done" : ""}"><input id="ref-step-${i}" type="checkbox" data-step="${i}" ${step ? "checked" : ""} ${enabled ? "" : "disabled"}>
          <span>${label}${step ? `<small>${step.owner} · ${date(step.when)}</small>` : ""}</span></label>`;
      }).join("")}</div>
      <p class="hint">${count ? "To correct an earlier step, uncheck completed steps in reverse order." : r.owner ? "You can change the destination and deadline before the first step." : "Assign an owner to begin."}</p>
    </section>`;
  }
  function bindReferral(item) {
    const refresh = id => {
      dirty = true;
      if (filter === "referrals" && !Workflow.referralOpen(item)) filter = "all";
      render();
      byId(id)?.focus({preventScroll:true});
    };
    byId("start-referral")?.addEventListener("click", () => {
      item.referral = Workflow.newReferral(item,state.now);
      refresh("ref-service");
      byId("ref-service").scrollIntoView({block:"center"});
    });
    const r = item.referral;
    if (!r) return;
    for (const field of ["service","owner","due"]) {
      byId("ref-" + field).addEventListener("change", e => {
        r[field] = field === "due" ? r.started + Number(e.target.value) * Workflow.day : e.target.value;
        refresh(e.target.id);
      });
    }
    byId("case-detail").querySelectorAll("[data-step]").forEach(el => el.addEventListener("change", () => {
      if (Workflow.setReferralStep(r,Number(el.dataset.step),el.checked,state.now)) refresh(el.id);
      else el.checked = !el.checked;
    }));
  }
  function restoreReferral(c, now) {
    if (!c.referral) return null;
    const {started, owner, due, service, steps} = c.referral;
    if (!Workflow.SERVICES.includes(service) || !["",...owners].includes(owner) ||
        !Number.isSafeInteger(started) || started < c.discharge || started > now ||
        !Number.isSafeInteger(due) || ![1,2,3,7].includes((due-started)/Workflow.day) ||
        !Array.isArray(steps) || steps.length > Workflow.REFERRAL_STEPS.length || (steps.length && !owner)) throw Error("referral");
    const r = {started, service, due, owner, steps: []};
    for (const step of steps) {
      r.owner = step.owner;
      if (!owners.includes(step.owner) || !Number.isSafeInteger(step.when) || step.when > now ||
          !Workflow.setReferralStep(r,r.steps.length,true,step.when)) throw Error("referral step");
    }
    r.owner = owner;
    return r;
  }
  function renderCase(item) {
    const box = byId("case-detail");
    if (!item) {
      box.innerHTML = `<div class="detail-empty">${icon("inbox")}<p>Select a patient to see details.</p></div>`;
      return;
    }
    const keepDraft = byId("detail-title")?.textContent === item.id && byId("log-note");
    const draft = keepDraft ? byId("log-note").value : "";
    const method = keepDraft ? box.querySelector("input[name=log-method]:checked")?.value : null;
    const status = Workflow.status(item);
    const reached = status === "Reached";
    const overdue = Workflow.isOverdue(item, state.now);
    const dementia = Workflow.hasDementia(item.input);
    const coverage = COVERAGE[item.input.coverage] ?? (item.input.dual === "yes" ? COVERAGE.dual : "—");
    const fact = (ic, label, value, cls = "") => `<div class="fact ${cls}">${icon(ic)}<div><span>${label}</span><strong>${esc(value)}</strong></div></div>`;
    const timeline = [...item.events].reverse().map(e => {
      const ok = e.type === "reached";
      const method = (e.method || "Phone").toLowerCase();
      return `<li class="${ok ? "t-reached" : "t-attempt"}"><span class="t-dot">${icon(ok ? "check" : "phone")}</span>
        <p class="t-title">${ok ? `Reached by ${esc(method)}` : `Not reached · ${esc(method)}`}</p>
        <p class="t-meta">${date(e.when)} · ${esc(e.owner)}</p>${e.note ? `<p class="t-note">${esc(e.note)}</p>` : ""}</li>`;
    }).concat(`<li class="t-added"><span class="t-dot">${icon("flag")}</span><p class="t-title">Added to follow-up list</p><p class="t-meta">${date(item.discharge)}</p></li>`).join("");
    let log;
    if (reached) log = `<div class="banner ok">${icon("check")}Patient reached on ${date(Workflow.reachedAt(item))}.</div>`;
    else if (!item.owner) log = `<div class="banner info">${icon("info")}Assign a coordinator to start logging contact.</div>`;
    else log = `<div class="log-card">
        <div class="field"><span class="label" id="method-label">Contact method</span>
          <div class="seg full methods" role="radiogroup" aria-labelledby="method-label">${Workflow.METHODS.map((m, i) =>
            `<label><input type="radio" name="log-method" value="${m}" ${i === 0 ? "checked" : ""}><span>${METHOD_LABEL[m]}</span></label>`).join("")}</div></div>
        <div class="field"><label for="log-note">Note <span class="muted">(optional)</span></label><input id="log-note" type="text" maxlength="280" placeholder="${dementia ? "e.g. Spoke with daughter (caregiver)" : "e.g. Left voicemail"}"></div>
        <div class="btn-row"><button class="btn" id="attempt" type="button">${icon("phone")} Not reached</button><button class="btn success" id="reached" type="button">${icon("check")} Reached</button></div>
      </div>`;
    const outcome = Workflow.eligibleOutcome(item, state.now)
      ? `<div class="seg full" role="radiogroup" aria-labelledby="outcome-label">
          <label><input type="radio" name="outcome" value="no" ${item.outcome === "no" ? "checked" : ""}><span>Not readmitted</span></label>
          <label><input type="radio" name="outcome" value="yes" ${item.outcome === "yes" ? "checked" : ""}><span>Readmitted</span></label></div>`
      : `<div class="locked">${icon("lock")}<div><strong>Available ${date(Workflow.earliestOutcome(item))}</strong>30 days after discharge</div></div>`;
    box.innerHTML = `
      <div class="detail-head">
        <div><span class="eyebrow">Patient case</span><h2 tabindex="-1" id="detail-title">${esc(item.id)}</h2><p>${esc(item.gap)}</p></div>
        <div class="detail-chips">${riskChip(item.assessment.band)}${dementiaChip(item.input)}${statusChip(item)}</div>
      </div>
      <div class="facts">
        ${fact("clock", "Outreach target", date(item.due), overdue ? "late" : "")}
        ${fact("calendar", "Discharged", date(item.discharge))}
        ${fact("user", "Patient", `${item.input.age} yrs · ${coverage}`)}
        ${fact("home", "Going to", DESTINATION[item.input.destination] ?? item.input.destination)}
      </div>
      ${dementia ? `<div class="banner flag">${icon("heart")}Dementia or memory problems. Check permission and availability before including a caregiver.</div>` : ""}
      <div class="field"><label for="case-owner">Assigned to</label>
        <select id="case-owner" ><option value="">Unassigned</option>${owners.map(o => `<option ${item.owner === o ? "selected" : ""}>${o}</option>`).join("")}</select></div>
      ${log}
      ${status === "Attempted" ? `<p class="retry">Not reached. Try again${item.due <= state.now ? " now" : " by " + date(item.due)} or ask the coordinator to review the case.</p>` : ""}
      ${referralPanel(item)}
      <h3 class="section-h">Outreach history</h3><ol class="timeline">${timeline}</ol>
      <h3 class="section-h" id="outcome-label">30-day outcome for ${esc(item.id)}</h3>${outcome}
      <div class="detail-foot"><button type="button" class="danger-link" id="remove-case">${icon("trash")} Remove from list</button></div>`;
    if (byId("log-note")) {
      byId("log-note").value = draft;
      for (const option of box.querySelectorAll("input[name=log-method]")) if (option.value === method) option.checked = true;
    }
    bindReferral(item);
    byId("case-owner").disabled = reached;
    byId("case-owner").addEventListener("change", e => {
      item.owner = e.target.value;
      if (item.referral && !item.referral.owner && !item.referral.steps.length) item.referral.owner = item.owner;
      dirty = true;
      render();
      byId("case-owner").focus();
      say(item.owner ? `${item.id} assigned to ${item.owner}` : `${item.id} unassigned`);
    });
    const record = type => {
      const method = box.querySelector("input[name=log-method]:checked")?.value;
      if (!Workflow.addOutreach(item, type, state.now, { method, note: byId("log-note").value })) return;
      byId("log-note").value = "";
      if (type === "reached" && ["open","late"].includes(filter)) filter = "reached";
      dirty = true;
      render();
      (byId("case-list").querySelector(`[data-case="${item.id}"]`) ? byId("detail-title") : byId("page-title")).focus({ preventScroll: true });
      say(type === "reached" ? `${item.id} marked as reached` : `${item.id}: contact attempt logged`);
    };
    byId("attempt")?.addEventListener("click", () => record("attempt"));
    byId("reached")?.addEventListener("click", () => record("reached"));
    box.querySelectorAll("input[name=outcome]").forEach(r => r.addEventListener("change", () => {
      item.outcome = r.value;
      dirty = true;
      renderReview();
      say(`${item.id}: outcome saved`);
    }));
    const remove = byId("remove-case");
    remove.addEventListener("click", () => {
      if (!armed(remove, `${icon("trash")} Click again to remove`)) return;
      state.cases = state.cases.filter(c => c !== item);
      dirty = true;
      render();
      say(`${item.id} removed`);
    });
  }
  /* ---------- Model & results ---------- */
  function renderReview() {
    const closed = state.cases.filter(i => Workflow.eligibleOutcome(i, state.now));
    const labeled = closed.filter(i => i.outcome !== null);
    const n = labeled.length;
    const events = labeled.filter(i => i.outcome === "yes").length;
    const avg = n ? labeled.reduce((s, i) => s + i.assessment.score, 0) / n : 0;
    const brier = n ? labeled.reduce((s, i) => s + (i.assessment.score / 100 - Number(i.outcome === "yes")) ** 2, 0) / n : 0;
    const m = Workflow.queueMeasures(state.cases, state.now);
    byId("session-tiles").innerHTML = [
      ["Eligible at 30 days", closed.length], ["Outcomes recorded", n], ["Readmitted", events],
    ].map(([k, v]) => `<div class="mini"><span>${k}</span><strong>${v}</strong></div>`).join("");
    byId("observed-metrics").innerHTML = [
      ["Average predicted risk", "", n ? avg.toFixed(0) + "%" : "—"],
      ["Brier score", "Lower is better", n ? brier.toFixed(3) : "—"],
      ["First attempt on time", "Cases whose deadline has arrived", ratio(m.onTime, m.closed)],
      ["Referrals closed", "", ratio(state.cases.filter(i => i.referral && !Workflow.referralOpen(i)).length, state.cases.filter(i => i.referral).length)],
      ["Reached on time", "Same cases, successful contact only", ratio(m.reachedOnTime, m.closed)],
    ].map(([k, s, v]) => `<div class="kv-row"><span>${k}${s ? `<small>${s}</small>` : ""}</span><strong>${v}</strong></div>`).join("");
  }
  function render() {
    byId("clock").textContent = date(state.now);
    const open = state.cases.filter(i => Workflow.status(i) !== "Reached").length;
    const overdue = Workflow.queueMeasures(state.cases, state.now).overdue;
    const openBadge = byId("nav-open");
    openBadge.innerHTML = `${open}<span class="visually-hidden"> to contact</span>`;
    openBadge.title = `${open} to contact`;
    openBadge.hidden = !open;
    const lateBadge = byId("nav-overdue");
    lateBadge.innerHTML = `${overdue}<span class="lbl"> overdue</span>`;
    lateBadge.title = `${overdue} overdue`;
    lateBadge.hidden = !overdue;
    // One count on the right: red "N overdue" when anything is late, otherwise how many still need contact.
    const count = byId("nav-count");
    count.hidden = !open;
    count.classList.toggle("late", overdue > 0);
    count.textContent = overdue ? `${overdue} overdue` : String(open);
    count.title = `${open} to contact${overdue ? `, ${overdue} overdue` : ""}`;
    renderStats();
    renderList();
    renderReview();
  }
  /* ---------- Export / import ---------- */
  function exportSession() {
    const data = { synthetic: true, app_version: "0.6.0", model_id: model.model_id, exported_at: new Date().toISOString(), ...state };
    const href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = href;
    a.download = "discharge-followup-demo-session.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(href), 1000);
    dirty = false;
    say("Session exported");
  }
  function importSession(file) {
    file.text().then(text => {
      const data = JSON.parse(text);
      if (!data?.synthetic || !Array.isArray(data.cases) || !Number.isSafeInteger(data.now) ||
          data.now < start || data.now > start + 36500 * Workflow.day) throw Error("shape");
      const ids = new Set();
      const cases = data.cases.map(c => {
        if (!c.input || !/^CT-\d{3,8}$/.test(c.id) || ids.has(c.id) || !Number.isSafeInteger(c.discharge) ||
            c.discharge < start - 36500 * Workflow.day || c.discharge > data.now ||
            ![24,48,72].includes((c.due-c.discharge)/Workflow.hour) || !Number.isSafeInteger(c.due) ||
            !Array.isArray(c.events) || c.events.some(e => !e || !Number.isSafeInteger(e.when) ||
              e.when < c.discharge || e.when > data.now || !Workflow.METHODS.includes(e.method || "Phone") ||
              !owners.includes(e.owner) || !["attempt","reached"].includes(e.type))) throw Error("case");
        ids.add(c.id);
        return {
          referral: restoreReferral(c, data.now), id: String(c.id), discharge: c.discharge, due: c.due, input: c.input, gap: String(c.gap ?? ""),
          owner: owners.includes(c.owner) ? c.owner : "", outcome: c.outcome === "yes" || c.outcome === "no" ? c.outcome : null,
          events: Array.isArray(c.events) ? c.events.filter(e => e && (e.type === "attempt" || e.type === "reached") && typeof e.when === "number") : [],
          assessment: Workflow.assessment(model, c.input),
        };
      });
      const nextId = cases.reduce((n,c) => Math.max(n,Number(c.id.slice(3))+1),101);
      state = { now: data.now, nextId: Number.isSafeInteger(data.nextId) ? Math.max(data.nextId,nextId) : nextId, cases };
      byId("case-detail").replaceChildren();
      selectedId = cases[0]?.id;
      filter = "all";
      dirty = false;
      render();
      say(`Imported ${cases.length} cases${data.model_id !== model.model_id ? " · Rescored with the current model" : ""}`);
    }).catch(() => say("That file isn't a session export from this demo", true));
  }
  /* ---------- Events ---------- */
  form.addEventListener("change", e => {
    if (e.target.name === "conditions" && e.target.checked) noConditions.checked = false;
    if (e.target === noConditions && noConditions.checked) conditionInputs().forEach(el => { el.checked = false; });
    byId("sample-select").value = "";
    update();
  });
  form.addEventListener("input", e => { if (e.target.type === "number") update(); });
  document.querySelector('button[form="assessment-form"][type="reset"]').addEventListener("click", e => {
    e.preventDefault();
    clearForm();
  });
  form.addEventListener("submit", e => e.preventDefault());
  byId("jump-result").addEventListener("click", () => {
    const result = byId("result");
    result.focus({preventScroll:true});
    result.scrollIntoView({block:"start"});
  });
  byId("sample-select").addEventListener("change", e => loadExample(e.target.value));
  queueForm.addEventListener("change", e => {
    if (e.target.name === "hours") customHours = true;
    if (e.target.name === "gap") customReason = true;
    updateTarget();
  });
  // Click handler, not form submit: sandboxed previews (SharePoint, Teams, email) block form submission.
  queueForm.addEventListener("submit", e => e.preventDefault());
  byId("add-case").addEventListener("click", () => {
    if (!pending) return;
    if (!queueForm.elements.gap.value) { queueForm.elements.gap.focus(); say("Choose a reason for follow-up", true); return; }
    const { gap, hours, owner } = Object.fromEntries(new FormData(queueForm));
    const id = "CT-" + state.nextId++;
    state.cases.push({ id, ...pending, discharge: state.now, gap, owner, due: state.now + Number(hours) * Workflow.hour, events: [], outcome: null });
    dirty = true;
    if (queueForm.elements.referral.checked) {
      const item = state.cases.at(-1);
      item.referral = Workflow.newReferral(item,state.now);
    }
    selectedId = id;
    filter = "open";
    clearForm();
    render();
    showPage("queue");
    say(`${id} added${owner ? " and assigned to " + owner : ""}`);
  });
  byId("case-filter").addEventListener("click", e => {
    const b = e.target.closest("[data-filter]");
    if (!b) return;
    filter = b.dataset.filter;
    renderList();
  });
  byId("case-sort").addEventListener("change", renderList);
  byId("case-list").addEventListener("click", e => {
    const row = e.target.closest("[data-case]");
    if (!row) return;
    selectedId = row.dataset.case;
    renderList();
    if (window.matchMedia("(max-width: 1060px)").matches) {
      const top = byId("case-detail").getBoundingClientRect().top + window.scrollY - topbar.offsetHeight - 12;
      window.scrollTo({ top, behavior: "smooth" });
    }
    byId("detail-title").focus({ preventScroll: true });
  });
  const advance = days => { state.now += days * Workflow.day; dirty = true; render(); say(`Simulated time moved ahead ${days} day${days === 1 ? "" : "s"}`); };
  byId("advance").addEventListener("click", () => advance(1));
  byId("advance-month").addEventListener("click", () => advance(30));
  byId("reset").addEventListener("click", () => {
    const btn = byId("reset");
    if (dirty && !armed(btn, "Click again to reset", "Reset")) return;
    btn.dataset.armed = ""; btn.classList.remove("armed"); btn.textContent = "Reset";
    reset();
    say("Demo reset");
  });
  byId("open-review").addEventListener("click", () => showPage("review"));
  byId("back").addEventListener("click", () => showPage(lastPage));
  byId("export").addEventListener("click", exportSession);
  byId("import").addEventListener("change", e => { if (e.target.files[0]) importSession(e.target.files[0]); e.target.value = ""; });
  window.addEventListener("beforeunload", e => { if (dirty) { e.preventDefault(); e.returnValue = ""; } });
  const mt = model.metrics;
  const synthetic = model.model_id === "synthetic-logistic-v2";
  byId("model-source").textContent = `Logistic regression · ${synthetic ? "500 fictional discharges" : `trained on ${model.source ?? "an extract"}`} · ${model.features.length} factors`;
  byId("dementia-note").textContent = DEMENTIA_IN_SCORE
    ? "Dementia is part of this model's score (trained on data with a Dementia column)."
    : "Dementia is recorded and adds caregiver steps, but isn't in the score until the model is retrained on data that includes it.";
  const outOfFold = !!mt.evaluation;
  const perf = [
    ["Records", outOfFold ? "Training / out-of-fold predictions" : "Training / test", `${mt.training_rows} / ${mt.holdout_rows}`],
    [outOfFold ? "Out-of-fold AUC" : "AUC on test set", "0.5 = chance, 1.0 = perfect", mt.roc_auc.toFixed(2)],
  ];
  if (mt.cv_roc_auc_mean !== undefined) perf.push(["AUC, 5-fold cross-validation", "More stable estimate", `${mt.cv_roc_auc_mean.toFixed(2)} ± ${mt.cv_roc_auc_sd.toFixed(2)}`]);
  perf.push(
    ["Average precision", `${outOfFold ? "Full sample" : "Test set"} readmission rate is ${Math.round(100 * mt.holdout_events / mt.holdout_rows)}%`, mt.average_precision.toFixed(2)],
    ["Brier score", `Lower is better. Guessing the average gives ${mt.baseline_brier.toFixed(3)}`, mt.brier.toFixed(3)],
  );
  byId("training-metrics").innerHTML = perf.map(([k, s, v]) => `<div class="kv-row"><span>${k}<small>${s}</small></span><strong>${v}</strong></div>`).join("");
  reset();
  showPage("assess", false);
})();
