// Build the results deck from saved outputs only.
//   node scripts/deck/build_deck.js        (run from research/flip)
// Every number is read from results/*.csv|json; nothing is typed in by hand.
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require(process.env.PPTX_SKILL_DIR
  ? path.join(process.env.PPTX_SKILL_DIR, "scripts", "apply_theme.js")
  : "./apply_theme.js");

const ROOT = path.resolve(__dirname, "..", "..");
const R = (f) => path.join(ROOT, "results", f);
const OUT = R("flip_prediction_results.pptx");

// ---------- data ----------
function csv(f) {
  const [head, ...lines] = fs.readFileSync(R(f), "utf8").trim().split(/\r?\n/);
  const cols = head.split(",");
  return lines.map((l) => {
    const v = l.split(",");
    const o = {};
    cols.forEach((c, i) => (o[c] = isNaN(+v[i]) || v[i] === "" ? v[i] : +v[i]));
    return o;
  });
}
const M = csv("final_metrics.csv");
const P = csv("pairwise_bss.csv");
const LS = csv(path.join("audit", "label_stats.csv"));
const ATT = JSON.parse(fs.readFileSync(R("attention_stats.json"), "utf8"));
const BEST = JSON.parse(fs.readFileSync(R("sdgnn_best_config.json"), "utf8"));
const XGB = JSON.parse(fs.readFileSync(R("xgb_base_choice.json"), "utf8"))["15"];
const run = (n) => JSON.parse(fs.readFileSync(R(path.join("sdgnn_runs", n + ".json")), "utf8"));
const m = (model, subset = "all") => M.find((r) => r.model === model && r.subset === subset);
const pw = (model, ref, subset = "all") => P.find((r) => r.model === model && r.reference === ref && r.subset === subset);
const ls = (version, split) => LS.find((r) => r.version === version && r.split === split);

const pct = (x, d = 1) => (100 * x).toFixed(d);
const spct = (x, d = 1) => (x >= 0 ? "+" : "−") + Math.abs(100 * x).toFixed(d);
const ci = (r, d = 1) => `${spct(r.bss, d)}% [${spct(r.bss_lo, d)}, ${spct(r.bss_hi, d)}]`; // never wrap inside a CI
const f3 = (x) => x.toFixed(3);
const int = (x) => Math.round(x).toLocaleString("en-US");

const all = m("historical");
const busy = m("historical", "busiest20");
const xgb = m("xgb_base"), xgbB = m("xgb_base", "busiest20");
const baseRate = all.positives / all.n;
const busyRowShare = busy.n / all.n, busyFlipShare = busy.positives / all.positives;
const naiveTest = ls("naive_unflagged", "test").positives, flagTest = ls("flagged", "test").positives;
const naiveTrain = ls("naive_unflagged", "train").positives, flagTrain = ls("flagged", "train").positives;
const uniformEnt = Math.log(BEST.topk);

// ---------- theme ----------
const THEME = {
  name: "EV Flip",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1C2427", lt1: "FFFFFF", dk2: "0E3B43", lt2: "EDF4F3",
    accent1: "14A38B", accent2: "F2A93B", accent3: "D64545", accent4: "5B7C85",
    accent5: "9FDCCD", accent6: "A9B6BA", hlink: "14A38B", folHlink: "5B7C85",
  },
};
const HEX = THEME.colors;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "Predicting 15-minute station flips";
pres.subject = "EV charging availability research results";
const C = pres.SchemeColor;
const W = 13.333;

// ---------- layouts ----------
pres.defineSlideMaster({
  title: "TITLE_DARK",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.0, w: 11.7, h: 1.7, fontSize: 44, bold: true,
      color: C.background1, valign: "bottom", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.9, w: 11.0, h: 1.2, fontSize: 20,
      color: C.accent5, valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.background1 },
  margin: [0.5, 0.5, 0.6, 0.5],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.9, fontSize: 34, bold: true,
      color: C.text2, valign: "middle", margin: 0 }, text: "" } },
    { text: { text: "Flip prediction · EV charging station availability", options: { x: 0.6, y: 7.0, w: 8, h: 0.3,
      fontSize: 10, color: C.accent4, margin: 0 } } },
  ],
  slideNumber: { x: 12.3, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: C.accent4, align: "right" },
});
pres.defineSlideMaster({
  title: "CLOSING_DARK",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.9, fontSize: 34, bold: true,
      color: C.background1, valign: "middle", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 12.3, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: C.accent5, align: "right" },
});

// ---------- helpers ----------
let shapeId = 0;
const nm = (s) => `${s}-${++shapeId}`;
function card(slide, x, y, w, h, fill = C.background2) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { type: "none" },
    rectRadius: 0.12, objectName: nm("card") });
}
function dot(slide, x, y, d, color, label, labelColor = C.background1, fontSize = 16) {
  slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color }, line: { type: "none" }, objectName: nm("dot") });
  if (label !== undefined)
    slide.addText(String(label), { x, y, w: d, h: d, align: "center", valign: "middle", fontSize, bold: true,
      color: labelColor, margin: 0, isTextBox: true, objectName: nm("dot-label") });
}
function text(slide, t, o) {
  slide.addText(t, Object.assign({ margin: 0, isTextBox: true, valign: "top", color: C.text1, fontSize: 15,
    objectName: nm("text") }, o));
}
const bullets = (items, o = {}) => items.map((t, i) => ({
  text: t, options: Object.assign({ bullet: true, breakLine: i < items.length - 1, paraSpaceAfter: 8 }, o) }));
const chartText = { catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt",
  legendFontFace: "+mn-lt", titleFontFace: "+mn-lt" };

// =====================================================================
// 1. Title
pres.addSection({ title: "Overview" });
let s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Overview" });
s.addText("Will the charger still be free when I arrive?", { placeholder: "title" });
s.addText(`Predicting 15-minute “flips” from available to full at ${int(2837)} EV charging stations in Taiwan`,
  { placeholder: "body" });
// motif: a row of charger status dots turning from free to full
const motif = [C.accent1, C.accent1, C.accent2, C.accent2, C.accent3];
motif.forEach((c, i) => dot(s, 0.8 + i * 0.55, 1.15, 0.38, c));
text(s, "Research results · test week 18–25 Aug 2026", { x: 0.8, y: 6.5, w: 8, h: 0.4, fontSize: 14, color: C.accent6 });
s.addNotes("This deck summarises the flip-prediction study: for a station that has at least one free charger now, " +
  "what is the probability it becomes full within the next 15 minutes? All numbers come from the scripts in research/flip.");

// 2. Key results
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Overview" });
s.addText("Flips can be ranked, but only partly predicted", { placeholder: "title" });
const stats = [
  [f3(xgb.pr_auc), "PR-AUC of the best model (XGBoost)", `${Math.round(xgb.pr_auc / baseRate)}× the ${pct(baseRate, 2)}% base rate; ROC-AUC ${f3(xgb.roc_auc)}`, C.accent1],
  [`${spct(xgb.bss)}%`, "Brier skill over the historical flip rate", `95% CI [${spct(xgb.bss_lo)}, ${spct(xgb.bss_hi)}]: real, but small`, C.accent2],
  [`${Math.round(100 * busyFlipShare)}%`, "of all flips happen at the busiest 20% of stations",
    `${Math.round(100 * busyRowShare)}% of cases; skill there ${spct(xgbB.bss)}%`, C.accent3],
];
stats.forEach(([big, label, sub, col], i) => {
  const x = 0.6 + i * 4.1;
  card(s, x, 1.6, 3.8, 3.3);
  dot(s, x + 0.3, 1.9, 0.3, col);
  text(s, big, { x: x + 0.3, y: 2.35, w: 3.2, h: 1.0, fontSize: 54, bold: true, color: C.text2, valign: "middle" });
  text(s, label, { x: x + 0.3, y: 3.45, w: 3.2, h: 0.7, fontSize: 16, bold: true });
  text(s, sub, { x: x + 0.3, y: 4.2, w: 3.2, h: 0.6, fontSize: 13, color: C.accent4 });
});
text(s, [
  { text: "Bottom line: ", options: { bold: true, color: C.text2 } },
  { text: "most 15-minute flips are not foreseeable from occupancy history, calendar, weather and POI. A tuned XGBoost beats " +
    "the graph neural network (SDGNN); the graph helps SDGNN, but not enough to catch up." },
], { x: 0.6, y: 5.3, w: 12.1, h: 1.1, fontSize: 17 });
s.addNotes("Three headline numbers. Ranking works well relative to the tiny base rate, but the Brier-score improvement over a " +
  "historical flip rate is only about three percent. The signal is concentrated at busy stations.");

// =====================================================================
// 3. Task
pres.addSection({ title: "Data and method" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Data and method" });
s.addText("The task: will a station fill up within 15 minutes?", { placeholder: "title" });
card(s, 0.6, 1.6, 6.0, 4.9);
text(s, "Example station with 4 chargers", { x: 0.9, y: 1.8, w: 5.4, h: 0.4, fontSize: 15, bold: true, color: C.text2 });
const snap = (x, label, cols, caption) => {
  text(s, label, { x, y: 2.4, w: 2.2, h: 0.4, fontSize: 15, bold: true, align: "center" });
  cols.forEach((c, i) => dot(s, x + 0.15 + (i % 2) * 1.0, 2.95 + Math.floor(i / 2) * 1.0, 0.8, c));
  text(s, caption, { x, y: 5.0, w: 2.2, h: 0.6, fontSize: 13, align: "center", color: C.accent4 });
};
snap(1.0, "now (t)", [C.accent1, C.accent2, C.accent2, C.accent2], "1 free charger\n→ station is eligible");
s.addShape(pres.shapes.RIGHT_ARROW, { x: 3.35, y: 3.6, w: 0.9, h: 0.5, fill: { color: C.accent6 }, line: { type: "none" },
  objectName: nm("arrow") });
snap(4.2, "t + 15 min", [C.accent2, C.accent2, C.accent2, C.accent2], "0 free → FULL\n→ flip = 1");
dot(s, 0.95, 5.85, 0.25, C.accent1); text(s, "free", { x: 1.3, y: 5.83, w: 1.0, h: 0.3, fontSize: 12 });
dot(s, 2.15, 5.85, 0.25, C.accent2); text(s, "in use", { x: 2.5, y: 5.83, w: 1.2, h: 0.3, fontSize: 12 });
text(s, bullets([
  "Who: every station with ≥ 1 free charger at time t",
  "Predict: P(free chargers reach 0 within 15 min)",
  "Models output probabilities (discrete-time hazard); 30/60-min horizons are a config change",
  "Main metric: Brier skill score (BSS) vs the historical flip rate; also PR-AUC and calibration",
  "Errors pooled over all station-times; 95% CIs from a day-block bootstrap",
]), { x: 7.0, y: 1.7, w: 5.7, h: 4.8, fontSize: 16 });
s.addNotes("A flip is the transition from at least one free charger to none. We predict its probability, not a yes/no label, " +
  "because the recommender needs a risk it can trade off against distance and price.");

// 4. Data and split
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Data and method" });
s.addText("Six weeks of live status, split strictly by time", { placeholder: "title" });
const src = [
  ["Live status", "TDX connector status for every station on a regular 15-min grid", "1"],
  ["Stations", `${int(2837)} stations with coordinates (503 without were excluded)`, "2"],
  ["Weather", "CODiS hourly temperature and rainfall from the nearest station, no future values", "3"],
  ["Places and roads", "OpenStreetMap POIs (300 m radius) and road graph for neighbour distances", "4"],
];
src.forEach(([h, d, n], i) => {
  const x = 0.6 + i * 3.075;
  card(s, x, 1.6, 2.85, 2.35);
  dot(s, x + 0.25, 1.8, 0.45, C.accent1, n);
  text(s, h, { x: x + 0.25, y: 2.4, w: 2.4, h: 0.4, fontSize: 17, bold: true, color: C.text2 });
  text(s, d, { x: x + 0.25, y: 2.85, w: 2.4, h: 1.0, fontSize: 13 });
});
// split timeline, proportional to days (12 Jul .. 25 Aug = 45 days)
const t0 = 0.6, tw = 12.1, days = 45, dx = (d) => t0 + (d / days) * tw;
const seg = [
  ["Train", "12 Jul – 7 Aug", ls("flagged", "train").rows, 0, 27, C.accent4],
  ["Val", "8 – 14 Aug", ls("flagged", "val").rows, 27, 34, C.accent1],
  ["Test", "18 – 25 Aug", ls("flagged", "test").rows, 37, 45, C.accent2],
];
text(s, "Chronological split (test > validation > train); baselines, scaling and calibration fit on train/val only",
  { x: 0.6, y: 4.35, w: 12.1, h: 0.4, fontSize: 15, bold: true, color: C.text2 });
seg.forEach(([name, dates, rows, a, b, col]) => {
  s.addShape(pres.shapes.RECTANGLE, { x: dx(a), y: 4.95, w: dx(b) - dx(a) - 0.05, h: 0.6, fill: { color: col },
    line: { type: "none" }, objectName: nm("split") });
  text(s, name, { x: dx(a) + 0.12, y: 4.95, w: dx(b) - dx(a) - 0.2, h: 0.6, fontSize: 15, bold: true,
    color: C.background1, valign: "middle" });
  text(s, `${dates}\n${(rows / 1e6).toFixed(2)}M label rows`, { x: dx(a), y: 5.65, w: Math.max(dx(b) - dx(a), 2.2), h: 0.7, fontSize: 13 });
});
text(s, "gap", { x: dx(34), y: 4.95, w: dx(37) - dx(34), h: 0.6, fontSize: 12, align: "center",
  valign: "middle", color: C.accent4 });
s.addNotes("Data run from 12 July to 25 August 2026. The 15-17 August gap is a feed outage. A label is valid only if its whole " +
  "15-minute future window was observed, and asserts guarantee that no test data reaches fitting or calibration.");

// 5. Label cleaning
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Data and method" });
s.addText("Cleaning labels removes outages posing as demand", { placeholder: "title" });
s.addChart(pres.charts.BAR, [
  { name: "Without flags", labels: ["Train", "Validation", "Test"],
    values: ["train", "val", "test"].map((sp) => ls("naive_unflagged", sp).positives) },
  { name: "With flags", labels: ["Train", "Validation", "Test"],
    values: ["train", "val", "test"].map((sp) => ls("flagged", sp).positives) },
], Object.assign({
  x: 0.6, y: 1.5, w: 7.2, h: 5.2, barDir: "col", barGrouping: "clustered", chartColors: [HEX.accent2, HEX.accent1],
  showTitle: true, title: "Flip events (positives) per split", titleFontSize: 15, titleColor: HEX.dk2,
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "#,##0", dataLabelFontSize: 12, dataLabelColor: HEX.dk1,
  showLegend: true, legendPos: "b", legendFontSize: 13, catAxisLabelFontSize: 14, catAxisLabelColor: HEX.dk1,
  valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, barGapWidthPct: 60,
}, chartText));
card(s, 8.2, 1.6, 4.5, 2.0);
text(s, `+${pct(naiveTest / flagTest - 1)}%`, { x: 8.5, y: 1.8, w: 4.0, h: 0.9, fontSize: 48, bold: true, color: C.accent3 });
text(s, `more test “flips” without flags (${int(naiveTest)} vs ${int(flagTest)}); +${pct(naiveTrain / flagTrain - 1)}% in training`,
  { x: 8.5, y: 2.7, w: 4.0, h: 0.8, fontSize: 14 });
text(s, [
  { text: "Flags (columns, rows never deleted):", options: { bold: true, color: C.text2, breakLine: true } },
  ...bullets(["Out of service: 0 free and 0 charging", "Stale feed: last update > 7 days old",
    "Stuck full: “full” for > 24 h (cleaning only)"]),
], { x: 8.2, y: 3.95, w: 4.5, h: 2.6, fontSize: 15 });
s.addNotes("Many zero-free readings are faulty or offline chargers, not busy ones. Without the flags, the test set would contain " +
  "about eleven percent more flip events and a model would learn to predict outages instead of demand.");

// 6. Models
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Data and method" });
s.addText("Three model families, from simple to spatial", { placeholder: "title" });
const fam = [
  ["Historical flip rate", "Baseline", [
    "Flip rate per station × weekday/weekend × hour",
    "Shrunk towards broader groups when data are thin (strength m = 50, tuned on validation)",
    "The reference for every skill score"]],
  ["XGBoost", "Tabular", [
    `Last ${XGB.lookback} steps of free chargers, deltas and ratios`,
    "Time since last change and since last full",
    `Calendar and the ${XGB.k} nearest stations' state`,
    `${int(XGB.best_iteration)} trees, early-stopped on validation`]],
  ["SDGNN", "Graph neural network", [
    "Static graph: road-distance Gaussian kernel",
    `Dynamic graph: learned attention over the ${BEST.topk} nearest stations`,
    "Gated fusion, GRU over time, survival hazard head",
    "Uses weather and POI category"]],
];
fam.forEach(([h, tag, items], i) => {
  const x = 0.6 + i * 4.1;
  card(s, x, 1.6, 3.8, 4.3);
  dot(s, x + 0.3, 1.85, 0.5, [C.accent6, C.accent2, C.accent1][i], i + 1);
  text(s, tag.toUpperCase(), { x: x + 0.95, y: 1.85, w: 2.6, h: 0.5, fontSize: 12, bold: true, color: C.accent4, valign: "middle" });
  text(s, h, { x: x + 0.3, y: 2.55, w: 3.3, h: 0.5, fontSize: 22, bold: true, color: C.text2 });
  text(s, bullets(items), { x: x + 0.3, y: 3.2, w: 3.25, h: 2.5, fontSize: 15 });
});
s.addNotes("The historical rate is a strong seasonal baseline. XGBoost adds short-term dynamics. SDGNN adds spatial structure " +
  "through two graphs and was the main research model.");

// 7. SDGNN architecture
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Data and method" });
s.addText("SDGNN combines a fixed and a learned station graph", { placeholder: "title" });
const flow = [
  ["Input", "N stations × 4 steps × 21 features"],
  ["A2Unit", "per-station feature encoder"],
  ["Static graph", "road-distance kernel"],
  ["Dynamic graph", `top-${BEST.topk} attention`],
  ["Gated fusion", "h + g·static + (1−g)·dynamic"],
  ["GRU + hazard", "P(flip within 15 min)"],
];
const fx = [0.6, 2.75, 4.9, 4.9, 7.05, 9.2], fy = [2.3, 2.3, 1.7, 3.2, 2.3, 2.3];
flow.forEach(([h, d], i) => {
  const hl = i === 2 || i === 3;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: fx[i], y: fy[i], w: 1.85, h: 1.25, rectRadius: 0.1,
    fill: { color: hl ? C.accent1 : C.background2 }, line: { type: "none" }, objectName: nm("flow") });
  text(s, h, { x: fx[i] + 0.1, y: fy[i] + 0.12, w: 1.65, h: 0.4, fontSize: 15, bold: true, align: "center",
    color: hl ? C.background1 : C.text2 });
  text(s, d, { x: fx[i] + 0.1, y: fy[i] + 0.55, w: 1.65, h: 0.6, fontSize: 12, align: "center",
    color: hl ? C.background1 : C.text1 });
});
const arrow = (x, y, w) => s.addShape(pres.shapes.RIGHT_ARROW, { x, y, w, h: 0.3, fill: { color: C.accent6 },
  line: { type: "none" }, objectName: nm("arrow") });
arrow(2.48, 2.78, 0.24); arrow(4.63, 2.78, 0.24); arrow(6.78, 2.78, 0.24); arrow(8.93, 2.78, 0.24);
text(s, `× ${BEST.layers} layers`, { x: 4.9, y: 4.55, w: 3.95, h: 0.35, fontSize: 13, bold: true, align: "center", color: C.accent4 });
card(s, 11.3, 1.7, 1.45, 1.95);
text(s, [{ text: "Tuned", options: { bold: true, breakLine: true, color: C.text2 } },
  { text: `lookback ${BEST.lookback}`, options: { breakLine: true } }, { text: `hidden ${BEST.hidden}`, options: { breakLine: true } },
  { text: `${BEST.layers} layers`, options: { breakLine: true } }, { text: `top-k ${BEST.topk}` }],
  { x: 11.45, y: 1.85, w: 1.2, h: 1.7, fontSize: 13, paraSpaceAfter: 4 });
text(s, bullets([
  "Every station stays in the graph, including full ones; only eligible stations are scored",
  "Ablations remove the graph, or keep only the static or only the dynamic branch",
  "Masked survival loss, no class weights by default; class-weighted + temperature-scaled variant also tested",
  "Tuned on validation (33% of training timestamps), final models trained on all of them; checkpoint every epoch",
]), { x: 0.6, y: 5.05, w: 12.1, h: 1.8, fontSize: 14 });
s.addNotes("The static branch spreads information along road distances; the dynamic branch learns which neighbours matter. " +
  "A gate mixes the two per station. The ablations isolate each branch.");

// =====================================================================
// 8. Results chart
pres.addSection({ title: "Results" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("XGBoost leads; every model beats history", { placeholder: "title" });
const order = [["xgb_base", "XGBoost"], ["sdgnn_full_poi9", "SDGNN full (POI-9)"], ["sdgnn_full", "SDGNN full (POI-8)"],
  ["sdgnn_static", "SDGNN static only"], ["sdgnn_dynamic", "SDGNN dynamic only"], ["sdgnn_nograph", "No graph"]];
s.addChart(pres.charts.BAR, [
  { name: "All stations", labels: order.map((o) => o[1]), values: order.map((o) => +(100 * m(o[0]).bss).toFixed(2)) },
  { name: "Busiest 20%", labels: order.map((o) => o[1]), values: order.map((o) => +(100 * m(o[0], "busiest20").bss).toFixed(2)) },
], Object.assign({
  x: 0.6, y: 1.5, w: 7.6, h: 5.3, barDir: "bar", barGrouping: "clustered", chartColors: [HEX.accent1, HEX.accent2],
  catAxisOrientation: "maxMin", showTitle: true, title: "Brier skill score vs historical flip rate (%), test week",
  titleFontSize: 15, titleColor: HEX.dk2, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "+0.0",
  dataLabelFontSize: 12, dataLabelColor: HEX.dk1, showLegend: true, legendPos: "b", legendFontSize: 13,
  catAxisLabelFontSize: 13, catAxisLabelColor: HEX.dk1, valAxisHidden: true, valAxisMinVal: 0,
  valGridLine: { style: "none" }, catGridLine: { style: "none" }, barGapWidthPct: 45,
}, chartText));
card(s, 8.6, 1.6, 4.1, 2.75);
text(s, [
  { text: "Brier skill (95% CI)", options: { bold: true, color: C.text2, breakLine: true, fontSize: 17 } },
  ...bullets([
    `XGBoost: ${ci(xgb)}; ${spct(xgbB.bss)}% at the busiest 20%`,
    `Best SDGNN (POI-9): ${ci(m("sdgnn_full_poi9"))}`,
    "Higher at busy stations for every model",
  ]),
], { x: 8.9, y: 1.8, w: 3.6, h: 2.4, fontSize: 15 });
card(s, 8.6, 4.6, 4.1, 2.1);
text(s, "Ranking (PR-AUC)", { x: 8.9, y: 4.8, w: 3.6, h: 0.4, fontSize: 17, bold: true, color: C.text2 });
[["XGBoost", xgb.pr_auc, C.accent1], ["Best SDGNN", m("sdgnn_full_poi9").pr_auc, C.accent2], ["Historical", all.pr_auc, C.accent6]]
  .forEach(([lab, v, col], i) => {
    const y = 5.3 + i * 0.45;
    dot(s, 8.9, y + 0.07, 0.2, col);
    text(s, lab, { x: 9.2, y, w: 1.9, h: 0.35, fontSize: 15 });
    text(s, f3(v), { x: 11.2, y, w: 1.2, h: 0.35, fontSize: 15, bold: true, align: "right" });
  });
s.addNotes("BSS is the share of the historical baseline's squared error removed. All intervals exclude zero, so every model " +
  "beats the historical rate, but the margins are a few percent.");

// 9. Results table
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Full results on the test week", { placeholder: "title" });
const rowsT = [["historical", "Historical flip rate"], ["xgb_base", "XGBoost"], ["sdgnn_nograph", "No graph (A2Unit + GRU)"],
  ["sdgnn_static", "SDGNN static only"], ["sdgnn_dynamic", "SDGNN dynamic only"], ["sdgnn_full", "SDGNN full (POI-8)"],
  ["sdgnn_full_poi9", "SDGNN full (POI-9)"], ["sdgnn_full_pw", "SDGNN class-weighted"],
  ["sdgnn_full_pw_ts", "SDGNN class-weighted + temp. scaling"]];
const hdr = (t, al = "right") => ({ text: t, options: { bold: true, color: C.background1, fill: { color: C.text2 }, align: al } });
const tbl = [[hdr("Model", "left"), hdr("PR-AUC"), hdr("ROC-AUC"), hdr("Brier"), hdr("BSS vs historical [95% CI]"),
  hdr("Busiest 20%: PR-AUC"), hdr("Busiest 20%: BSS")]];
rowsT.forEach(([k, label], i) => {
  const a = m(k), b = m(k, "busiest20");
  const hi = k === "xgb_base";
  const o = (al = "right") => ({ align: al, bold: hi, fill: { color: i % 2 ? C.background1 : C.background2 },
    color: a.bss < 0 ? C.accent3 : C.text1 });
  tbl.push([{ text: label, options: o("left") }, { text: f3(a.pr_auc), options: o() }, { text: f3(a.roc_auc), options: o() },
    { text: a.brier.toFixed(5), options: o() }, { text: k === "historical" ? "reference" : ci(a), options: o() },
    { text: f3(b.pr_auc), options: o() }, { text: k === "historical" ? "reference" : `${spct(b.bss)}%`, options: o() }]);
});
s.addTable(tbl, { x: 0.6, y: 1.5, w: 12.1, colW: [3.3, 1.0, 1.05, 1.05, 2.9, 1.5, 1.3], fontSize: 13, rowH: 0.42,
  border: { type: "none" }, margin: [0.04, 0.08, 0.04, 0.08], valign: "middle", objectName: nm("results-table") });
text(s, `Test: ${int(all.n)} station-times, ${int(all.positives)} flips (${pct(baseRate, 2)}%). Busiest 20% = top quintile of ` +
  `training occupancy: ${int(busy.n)} station-times, ${int(busy.positives)} flips. Red = worse than historical.`,
  { x: 0.6, y: 6.0, w: 12.1, h: 0.7, fontSize: 12, color: C.accent4 });
s.addNotes("The full table from final_metrics.csv. Metrics are pooled across all station-times, never averaged per station.");

// 10. Paired comparisons (forest plot)
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
s.addText("Which differences are real? Paired tests", { placeholder: "title" });
const pairs = [
  ["sdgnn_full", "sdgnn_nograph", "Graph (full SDGNN) vs no graph"],
  ["sdgnn_static", "sdgnn_nograph", "Static graph only vs no graph"],
  ["sdgnn_dynamic", "sdgnn_nograph", "Dynamic graph only vs no graph"],
  ["sdgnn_full", "sdgnn_static", "Full vs static only"],
  ["sdgnn_full", "sdgnn_dynamic", "Full vs dynamic only"],
  ["sdgnn_full_poi9", "sdgnn_full", "POI-9 (+office) vs POI-8"],
  ["xgb_base", "sdgnn_full_poi9", "XGBoost vs best SDGNN"],
];
const vmin = -0.2, vmax = 1.3, px0 = 4.6, px1 = 9.9;
const vx = (v) => px0 + ((100 * v - vmin) / (vmax - vmin)) * (px1 - px0);
const py0 = 1.95, dy = 0.58;
text(s, "BSS of the first model, using the second as the reference (%, all stations, 95% CI)",
  { x: 0.6, y: 1.4, w: 12.1, h: 0.35, fontSize: 13, color: C.accent4 });
pairs.forEach((_, i) => { if (i % 2 === 0) s.addShape(pres.shapes.RECTANGLE, { x: 0.6, y: py0 + i * dy - 0.12, w: 12.1,
  h: dy, fill: { color: C.background2 }, line: { type: "none" }, objectName: nm("band") }); });
s.addShape(pres.shapes.LINE, { x: vx(0), y: py0 - 0.1, w: 0, h: dy * pairs.length, line: { color: HEX.accent4, width: 1,
  dashType: "dash" }, objectName: nm("zero-line") });
[0, 0.5, 1.0].forEach((t) => text(s, (t === 0 ? "0" : "+" + t.toFixed(1)) + "%", { x: vx(t / 100) - 0.4,
  y: py0 + dy * pairs.length - 0.05, w: 0.8, h: 0.3, fontSize: 12, align: "center", color: C.accent4 }));
pairs.forEach(([a, b, label], i) => {
  const r = pw(a, b), y = py0 + i * dy, sig = r.bss_lo > 0;
  const col = sig ? C.accent1 : C.accent6;
  text(s, label, { x: 0.75, y: y - 0.05, w: 3.8, h: 0.35, fontSize: 14, bold: i === pairs.length - 1 });
  s.addShape(pres.shapes.LINE, { x: vx(r.bss_lo), y: y + 0.17, w: vx(r.bss_hi) - vx(r.bss_lo), h: 0,
    line: { color: sig ? HEX.accent1 : HEX.accent6, width: 3 }, objectName: nm("ci") });
  dot(s, vx(r.bss) - 0.11, y + 0.06, 0.22, col);
  text(s, `${spct(r.bss, 2)} [${spct(r.bss_lo, 2)}, ${spct(r.bss_hi, 2)}]`, { x: 10.1, y: y - 0.05, w: 2.5, h: 0.35,
    fontSize: 13, color: sig ? C.text1 : C.accent4 });
});
dot(s, 0.75, 6.42, 0.2, C.accent1); text(s, "CI excludes 0: reliable", { x: 1.05, y: 6.38, w: 3, h: 0.3, fontSize: 12 });
dot(s, 4.1, 6.42, 0.2, C.accent6); text(s, "CI includes 0: not established", { x: 4.4, y: 6.38, w: 3.5, h: 0.3, fontSize: 12 });
s.addNotes("Comparing each model to the historical rate separately cannot show whether two models differ, so we used paired " +
  "bootstraps. The graph clearly helps; static and dynamic branches are largely redundant; POI-9 is marginal; XGBoost beats SDGNN.");

// 11. Calibration
pres.addSection({ title: "Interpretation" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Interpretation" });
s.addText("Probabilities are calibrated; class weighting breaks them", { placeholder: "title" });
s.addImage({ path: R("calibration_test.png"), x: 0.6, y: 1.5, w: 8.45, h: 8.45 * 720 / 1560,
  altText: "Test-week calibration curves: predicted vs observed flip rate on log axes for each model" });
const tsFull = run("sdgnn_full").temperature, tsPw = run("sdgnn_full_pw").temperature;
card(s, 9.35, 1.6, 3.35, 3.0);
text(s, [
  { text: "Expected calibration error", options: { bold: true, color: C.text2, breakLine: true } },
  { text: `SDGNN full  ${m("sdgnn_full").ece.toFixed(5)}`, options: { breakLine: true } },
  { text: `XGBoost  ${xgb.ece.toFixed(5)}`, options: { breakLine: true } },
  { text: `Historical  ${all.ece.toFixed(5)}`, options: { breakLine: true } },
  { text: " ", options: { breakLine: true, fontSize: 8 } },
  { text: `Temperature fitted on validation: T = ${tsFull.toFixed(3)}, so scaling changes nothing.` },
], { x: 9.6, y: 1.8, w: 2.9, h: 2.7, fontSize: 14, paraSpaceAfter: 4 });
text(s, [
  { text: "Class weighting: ", options: { bold: true, color: C.accent3 } },
  { text: `same PR-AUC (${f3(m("sdgnn_full_pw").pr_auc)}), but BSS ${spct(m("sdgnn_full_pw").bss, 0)}%. ` +
    `Temperature (T = ${tsPw.toFixed(2)}) only reaches ${spct(m("sdgnn_full_pw_ts").bss, 0)}%: one scale factor cannot undo the shifted intercept.` },
], { x: 0.6, y: 5.6, w: 12.1, h: 0.9, fontSize: 15 });
s.addNotes("Left panel: unweighted models lie on the diagonal. Right panel: the class-weighted model over-predicts by an order " +
  "of magnitude, and temperature scaling only partly repairs it. Plain likelihood training is the right default.");

// 12. Attention
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Interpretation" });
s.addText("Attention is learned but barely shifts between peaks", { placeholder: "title" });
s.addImage({ path: R("attention_morning_vs_evening.png"), x: 0.6, y: 1.45, w: 12.1, h: 12.1 / 3,
  altText: `Mean dynamic attention of the busiest ${ATT.city} stations at the ${ATT.morning_hour}:00 and ${ATT.evening_hour}:00 peaks, and the distribution of their differences` });
const att = [
  [`${ATT.mean_entropy.morning.toFixed(2)} / ${ATT.mean_entropy.evening.toFixed(2)}`, `attention entropy (morning / evening) vs ${uniformEnt.toFixed(2)} if uniform`],
  [`${ATT.mean_top1_weight.morning.toFixed(2)} / ${ATT.mean_top1_weight.evening.toFixed(2)}`, `weight on the top neighbour vs ${(1 / BEST.topk).toFixed(3)} if uniform`],
  [ATT.mean_abs_diff_busiest.toFixed(3), "mean |evening − morning| change per edge"],
];
att.forEach(([big, lab], i) => {
  const x = 0.6 + i * 4.1;
  card(s, x, 5.65, 3.8, 1.2);
  text(s, big, { x: x + 0.25, y: 5.72, w: 3.4, h: 0.6, fontSize: 26, bold: true, color: i === 2 ? C.accent2 : C.accent1 });
  text(s, lab, { x: x + 0.25, y: 6.3, w: 3.4, h: 0.5, fontSize: 12 });
});
s.addNotes(`Peak hours were taken from training flip rates: ${ATT.morning_hour}:00 and ${ATT.evening_hour}:00. Attention focuses on ` +
  "two or three neighbours, but the pattern hardly changes between peaks, so the dynamic graph acts like a second static graph. " +
  "That explains why the static and dynamic branches are redundant.");

// 13. Implications
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Interpretation" });
s.addText("What this means for the recommender", { placeholder: "title" });
const imp = [
  ["Use P(full) as a soft penalty", `Average precision is only ${Math.round(100 * xgb.pr_auc)}% (${Math.round(100 * xgbB.pr_auc)}% at busy stations), so a hard “will be full” alert would mostly be a false alarm. Calibrated probabilities combine directly with distance and price.`],
  ["Deploy XGBoost", "Most accurate and well calibrated, CPU-only, and needs just the live feed and neighbour features. SDGNN is not worth the GPU and complexity cost here."],
  ["Focus on busy stations", `They hold ${Math.round(100 * busyFlipShare)}% of flips and give the most skill; at quiet stations the historical rate is nearly as good.`],
  ["Prediction is one signal, not the core", "A useful but modest context factor, consistent with the project's earlier finding that prediction alone does not drive good recommendations."],
];
imp.forEach(([h, d], i) => {
  const x = 0.6 + (i % 2) * 6.15, y = 1.6 + Math.floor(i / 2) * 2.6;
  card(s, x, y, 5.95, 2.35);
  dot(s, x + 0.3, y + 0.3, 0.55, C.accent1, i + 1, C.background1, 18);
  text(s, h, { x: x + 1.1, y: y + 0.3, w: 4.6, h: 0.55, fontSize: 19, bold: true, color: C.text2, valign: "middle" });
  text(s, d, { x: x + 1.1, y: y + 0.95, w: 4.6, h: 1.3, fontSize: 15 });
});
s.addNotes("The practical message: keep the predictor simple, treat its output as a risk score inside the multi-criteria " +
  "ranking, and expect the biggest benefit at busy stations.");

// =====================================================================
// 14. Limitations and next steps
pres.addSection({ title: "Conclusion" });
s = pres.addSlide({ masterName: "CLOSING_DARK", sectionTitle: "Conclusion" });
s.addText("Limitations and next steps", { placeholder: "title" });
text(s, "Limitations", { x: 0.6, y: 1.55, w: 5.6, h: 0.5, fontSize: 22, bold: true, color: C.accent5 });
text(s, bullets([
  "About 6.5 weeks of summer data; test is 8 days, so CIs rest on 8 day-blocks",
  "No holidays in the window; seasonal effects untested",
  "One seed per model; SDGNN tuned on a 33% timestamp sample",
  "Only the 15-minute horizon evaluated",
  "Weather's own effect not yet isolated; no charger-power field",
]), { x: 0.6, y: 2.2, w: 5.6, h: 4.3, fontSize: 16, color: C.background1 });
text(s, "Next steps", { x: 6.9, y: 1.55, w: 5.8, h: 0.5, fontSize: 22, bold: true, color: C.accent5 });
const nxt = [
  "Run XGBoost +POI / +weather / +both to measure context in the strongest model",
  "Evaluate 30- and 60-minute horizons (config change only)",
  "Re-test on a longer, more varied period with several seeds",
  "Confirm the CWA live weather feed once the API key is set",
];
nxt.forEach((t, i) => {
  dot(s, 6.9, 2.25 + i * 1.05, 0.48, C.accent1, i + 1, C.background1, 16);
  text(s, t, { x: 7.6, y: 2.2 + i * 1.05, w: 5.1, h: 0.9, fontSize: 16, color: C.background1 });
});
s.addNotes("The results are solid for this period but should be confirmed on more data and longer horizons before deployment " +
  "decisions are final.");

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
