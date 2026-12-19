const Workflow = (() => {
  "use strict";
  const day = 86400000;
  const hour = 3600000;
  // Elixhauser conditions with van Walraven (2009) point weights.
  // Diabetes, hypertension and other zero-weight conditions are omitted because they do not change the score.
  const CONDITIONS = {
    chf: { label: "Heart failure", points: 7, common: true },
    arrhythmia: { label: "Irregular heartbeat (e.g. AFib)", points: 5, common: true },
    lung: { label: "COPD or other chronic lung disease", points: 3, common: true },
    kidney: { label: "Chronic kidney disease or kidney failure", points: 5, common: true },
    paralysis: { label: "Paralysis (e.g. after stroke)", points: 7, common: true },
    neuro: { label: "Parkinson's, seizures, MS or similar", points: 6, common: true },
    weight_loss: { label: "Weight loss or malnutrition", points: 6, common: true },
    cancer_spread: { label: "Cancer that has spread", points: 12, common: true },
    cancer: { label: "Cancer, not spread", points: 4, common: true },
    liver: { label: "Liver disease or cirrhosis", points: 11 },
    lymphoma: { label: "Lymphoma", points: 9 },
    pulm_circ: { label: "Pulmonary hypertension or clot in the lung", points: 4 },
    fluid: { label: "Dehydration, low sodium or other electrolyte problem", points: 5 },
    clotting: { label: "Bleeding or clotting disorder", points: 3 },
    pvd: { label: "Peripheral vascular disease", points: 2 },
    valve: { label: "Heart valve disease", points: -1 },
    obesity: { label: "Obesity", points: -4 },
    anemia_loss: { label: "Anemia from blood loss", points: -2 },
    anemia_def: { label: "Iron or vitamin deficiency anemia", points: -2 },
    drugs: { label: "Drug use disorder", points: -7 },
    depression: { label: "Depression", points: -3 },
  };
  // "dementia" and "other" can also appear in the conditions list. Neither has Elixhauser points.
  function elixhauser(conditions = []) {
    const set = new Set(conditions);
    if (set.has("cancer_spread")) set.delete("cancer"); // a non-metastatic tumour is not counted alongside metastatic cancer
    return [...set].reduce((total, key) => total + (CONDITIONS[key]?.points ?? 0), 0);
  }
  // Coded numbers (from coding or the archived dataset) take priority over the plain-language answers.
  const comorbidityScore = input => typeof input.comorbidity === "number" ? input.comorbidity : elixhauser(input.conditions);
  const usesCodedSvi = input => typeof input.svi === "number";
  const isDual = input => input.coverage === "dual" || input.dual === "yes";
  const hasDementia = input => input.dementia === true || input.dementia === "yes"
    || (Array.isArray(input.conditions) && input.conditions.includes("dementia"));
  const featureMap = {
    prior_admission: input => input.prior === "yes",
    dual_eligible: isDual,
    high_comorbidity: input => comorbidityScore(input) > 5,
    home_without_hha: input => input.destination === "Home",
    no_followup: input => input.followup === "no",
    short_stay: input => input.stay < 2,
    age_over_75: input => input.age > 75,
    // Social concerns stand in for SVI > 0.5 when no SVI is entered. This proxy is not validated.
    high_svi: input => usesCodedSvi(input) ? input.svi > 0.5 : input.social === "yes",
    snf_or_rehab: input => ["SNF", "Rehab Facility"].includes(input.destination),
    // Only used when the model was trained on data with a Dementia column.
    dementia: hasDementia,
  };
  const modelUses = (model, name) => model.features.includes(name);
  // Demo cut-offs, not clinical thresholds.
  const BANDS = { moderate: 35, high: 60 };
  const bandFor = score => score >= BANDS.high ? "High" : score >= BANDS.moderate ? "Moderate" : "Low";
  function assessment(model, input) {
    const indicators = model.features.map(name => {
      if (!featureMap[name]) throw new Error(`model.json uses an unknown feature: ${name}`);
      return Number(featureMap[name](input));
    });
    const contributions = indicators.map((value, index) =>
      ((value - model.means[index]) / model.scales[index]) * model.weights[index]);
    const logOdds = contributions.reduce((total, value) => total + value, model.intercept);
    const score = 100 / (1 + Math.exp(-logOdds));
    return { score, band: bandFor(score), indicators, contributions };
  }
  const suggestedHours = band => ({ High: 24, Moderate: 48, Low: 72 })[band] ?? 48;
  function status(item) {
    if (item.events.some(event => event.type === "reached")) return "Reached";
    return item.events.length ? "Attempted" : "Pending";
  }
  function firstOutreach(item) {
    return item.events[0]?.when ?? null;
  }
  function reachedAt(item) {
    return item.events.find(event => event.type === "reached")?.when ?? null;
  }
  function isOverdue(item, now) {
    return item.due < now && reachedAt(item) === null;
  }
  function queueMeasures(cases, now) {
    const closed = cases.filter(item => item.due <= now);
    const byDeadline = (when, due) => when !== null && when <= due;
    return {
      awaiting: cases.filter(item => reachedAt(item) === null).length,
      overdue: cases.filter(item => isOverdue(item, now)).length,
      reached: cases.filter(item => reachedAt(item) !== null).length,
      onTime: closed.filter(item => byDeadline(firstOutreach(item), item.due)).length,
      reachedOnTime: closed.filter(item => byDeadline(reachedAt(item), item.due)).length,
      closed: closed.length,
    };
  }
  // One optional referral per discharge. Its lifecycle is independent of phone contact.
  const SERVICES = ["Primary care", "Home health", "Social work", "Rehabilitation"];
  const REFERRAL_STEPS = [
    "Referral reason and destination verified",
    "Discharge summary attached",
    "Medication list attached",
    "Referral sent",
    "Receiving team confirmed receipt",
    "Follow-up arranged and referral closed",
  ];
  function newReferral(item, now) {
    return { service: SERVICES[0], owner: item.owner, started: now, due: now + 2 * day, steps: [] };
  }
  function referralStatus(r) {
    if (!r) return "";
    if (r.steps.length === REFERRAL_STEPS.length) return "Closed";
    if (!r.owner) return "Assign owner";
    return ["Missing information", "Missing information", "Missing information",
      "Ready to send", "Awaiting receipt", "Ready to close"][r.steps.length];
  }
  function referralOpen(item) {
    return !!item.referral && referralStatus(item.referral) !== "Closed";
  }
  function setReferralStep(r, index, checked, now) {
    if (!r || !r.owner || index < 0 || index >= REFERRAL_STEPS.length ||
        !Number.isInteger(index) || now < (r.steps.at(-1)?.when ?? r.started)) return false;
    if (checked && index === r.steps.length) r.steps.push({ when: now, owner: r.owner });
    else if (!checked && index === r.steps.length - 1) r.steps.pop();
    else return false;
    return true;
  }
  function earliestOutcome(item) {
    return item.discharge + 30 * day;
  }
  function eligibleOutcome(item, now) {
    return now >= earliestOutcome(item);
  }
  const METHODS = ["Phone", "Text message", "Home visit", "Video visit"];
  function addOutreach(item, type, now, details = {}) {
    if (!item.owner || reachedAt(item) !== null || now < item.discharge) return false;
    if (type !== "attempt" && type !== "reached") return false;
    const method = METHODS.includes(details.method) ? details.method : "Phone";
    const note = String(details.note ?? "").trim().slice(0, 280);
    item.events.push({ type, when: now, owner: item.owner, method, note });
    return true;
  }
  return {
    SERVICES, REFERRAL_STEPS, newReferral, referralStatus, referralOpen, setReferralStep,
    day, hour, CONDITIONS, METHODS, BANDS, elixhauser, comorbidityScore, usesCodedSvi, hasDementia, modelUses, bandFor,
    assessment, suggestedHours, status, firstOutreach, reachedAt, isOverdue, queueMeasures, earliestOutcome, eligibleOutcome, addOutreach,
  };
})();
if (typeof module !== "undefined") module.exports = Workflow;
