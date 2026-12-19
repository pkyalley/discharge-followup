// Browser workflow tests. Needs Node.js:  node --test tests/workflow.test.cjs
const test = require("node:test");
const assert = require("node:assert/strict");
const W = require("../src/workflow.js");
const model = require("../data/model.json");
const base = { age: 78, stay: 1, prior: "yes", coverage: "dual", comorbidity: 7, svi: 0.61, destination: "Home", followup: "no" };
const idx = name => model.features.indexOf(name);

test("dual eligibility only when coverage is both", () => {
  for (const coverage of ["medicare", "medicaid", "other"]) assert.equal(W.assessment(model, { ...base, coverage }).indicators[idx("dual_eligible")], 0);
  assert.equal(W.assessment(model, base).indicators[idx("dual_eligible")], 1);
});
test("contributions sum to the score", () => {
  const a = W.assessment(model, base);
  const logOdds = a.contributions.reduce((s, c) => s + c, model.intercept);
  assert.ok(Math.abs(100 / (1 + Math.exp(-logOdds)) - a.score) < 1e-9);
});
test("bands", () => { assert.equal(W.bandFor(34.9), "Low"); assert.equal(W.bandFor(35), "Moderate"); assert.equal(W.bandFor(60), "High"); });
test("outreach rules", () => {
  const item = { discharge: 0, due: 48 * W.hour, owner: "", events: [] };
  assert.equal(W.addOutreach(item, "attempt", W.hour), false);
  item.owner = "Coordinator A";
  assert.equal(W.addOutreach(item, "reached", W.hour), true);
  assert.equal(W.addOutreach(item, "attempt", 2 * W.hour), false);
});
test("due now is on time, a failed attempt does not count as reaching someone", () => {
  const item = {discharge:0, due:W.day, owner:"Coordinator A",events:[]};
  assert.equal(W.isOverdue(item, W.day-1), false);
  assert.equal(W.isOverdue(item, W.day), false);
  assert.ok(W.addOutreach(item,"attempt",W.day));
  assert.equal(W.isOverdue(item,W.day+1),true);
  assert.deepEqual(W.queueMeasures([item], W.day+1), {
    awaiting:1, overdue:1, reached:0, onTime:1, reachedOnTime:0, closed:1
  });
  W.addOutreach(item,"reached",2*W.day);
  assert.equal(W.isOverdue(item,2*W.day),false);
  assert.equal(W.queueMeasures([item],2*W.day).reachedOnTime,0);
});
test("referrals track documents, receipt and closure independently of contact", () => {
  const item = {discharge:0,owner:"",events:[]};
  const r = item.referral = W.newReferral(item,0);
  assert.equal(r.due,2*W.day);
  assert.equal(W.setReferralStep(r,0,true,0),false);
  item.owner = r.owner = "Coordinator A";
  assert.equal(W.setReferralStep(r,3,true,0),false);
  assert.ok(W.addOutreach(item,"reached",W.day));
  assert.equal(W.referralOpen(item),true);
  for (let i=0;i<4;i++) assert.ok(W.setReferralStep(r,i,true,W.day));
  assert.equal(W.referralStatus(r),"Awaiting receipt");
  assert.equal(W.setReferralStep(r,5,true,W.day),false);
  r.owner = "Coordinator B";
  assert.ok(W.setReferralStep(r,4,true,W.day));
  assert.ok(W.setReferralStep(r,5,true,2*W.day));
  assert.equal(r.steps[3].owner,"Coordinator A");
  assert.equal(W.referralOpen(item),false);
  assert.equal(W.setReferralStep(r,3,false,2*W.day),false);
  assert.ok(W.setReferralStep(r,5,false,2*W.day));
  assert.ok(W.referralOpen(item));
  assert.equal(W.status(item),"Reached");
});
test("30-day outcomes unlock at the exact boundary", () => {
  const item = {discharge:W.day};
  assert.equal(W.eligibleOutcome(item,31*W.day-1),false);
  assert.equal(W.eligibleOutcome(item,31*W.day),true);
});
test("Elixhauser points; Other and dementia add nothing", () => {
  assert.equal(W.elixhauser(["chf", "kidney"]), 12);
  assert.equal(W.elixhauser(["cancer_spread", "cancer"]), 12);
  assert.equal(W.elixhauser(["other", "dementia"]), 0);
});
test("dementia is a flag only while the model doesn't use it", () => {
  const plain = { ...base, comorbidity: undefined, conditions: ["chf"] };
  const withDementia = { ...plain, dementia: "yes" };
  assert.equal(W.hasDementia(withDementia), true);
  assert.equal(W.hasDementia({ ...plain, conditions: ["dementia"] }), true);
  assert.equal(W.modelUses(model, "dementia"), false);
  assert.equal(W.assessment(model, withDementia).score, W.assessment(model, plain).score);
});
test("dementia raises the score when a retrained model includes it", () => {
  const m = { ...model, features: [...model.features, "dementia"], means: [...model.means, 0.3],
    scales: [...model.scales, 0.46], weights: [...model.weights, 0.5] };
  const plain = { ...base, dementia: "no" };
  assert.ok(W.assessment(m, { ...plain, dementia: "yes" }).score > W.assessment(m, plain).score);
});
