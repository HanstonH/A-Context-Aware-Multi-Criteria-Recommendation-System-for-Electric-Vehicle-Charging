// Progress deck: 30/60-minute horizons + freeway traffic.
//   node scripts/deck/build_horizons_deck.js        (run from research/flip)
// Same theme and layouts as build_deck.js. Every number is read from results/mh/*.csv|json.
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require(process.env.PPTX_SKILL_DIR
  ? path.join(process.env.PPTX_SKILL_DIR, "scripts", "apply_theme.js")
  : "./apply_theme.js");

const ROOT = path.resolve(__dirname, "..", "..");
const R = (f) => path.join(ROOT, "results", "mh", f);
// Paris replication results (research/paris, `python -m pflip.run`)
const PR = (f) => path.join(ROOT, "..", "paris", "results", f);
// Decks live in research/presentations/ (git-ignored)
const OUT_DIR = path.join(ROOT, "..", "presentations");
fs.mkdirSync(OUT_DIR, { recursive: true });
const OUT = path.join(OUT_DIR, "flip_horizons_traffic.pptx");

// ---------- data ----------
function csv(f, resolve = R) {
  const [head, ...lines] = fs.readFileSync(resolve(f), "utf8").trim().split(/\r?\n/);
  const cols = head.split(",");
  return lines.map((l) => {
    const v = l.split(",");
    const o = {};
    cols.forEach((c, i) => (o[c] = isNaN(+v[i]) || v[i] === "" ? v[i] : +v[i]));
    return o;
  });
}
const json = (f) => JSON.parse(fs.readFileSync(R(f), "utf8"));
const MH = csv("multi_horizon_metrics.csv");
const PW = csv("pairwise_xgb_vs_sdgnn.csv");
const LS = csv("label_summary.csv");
const RS = csv("rescore_15_k4rows.csv");
const TM = csv("traffic_metrics.csv");
const TV = csv("traffic_vs_base.csv");
const NF = csv("traffic_near_far.csv");
const SEL = csv("traffic_radius_selection.csv");
const COV = json("traffic_coverage.json");
const SD = json(path.join("sdgnn_runs", "sdgnn_full_poi9.json"));
const XC = json("xgb_base_choice.json");
const HS = [15, 30, 60];
const IMP = Object.fromEntries(HS.map((h) => [h, csv(`xgb_traffic_importance_${h}.csv`).map((r) => ({ f: r[""], v: r["0"] }))]));

const m = (model, h, subset = "all") => MH.find((r) => r.model === model && r.horizon_min === h && r.subset === subset);
const pw = (h, subset = "all") => PW.find((r) => r.horizon_min === h && r.subset === subset);
const tv = (h, subset = "all") => TV.find((r) => r.horizon_min === h && r.subset === subset);
const tm = (model, h, subset = "all") => TM.find((r) => r.model === model && r.horizon_min === h && r.subset === subset);
const lab = (h, split = "test") => LS.find((r) => r.version === "flagged" && r.split === split && r.horizon_min === h);
const rs = (prefix, subset = "all") => RS.find((r) => r.model.startsWith(prefix) && r.subset === subset);

const pct = (x, d = 1) => (100 * x).toFixed(d);
const spct = (x, d = 1) => (x >= 0 ? "+" : "−") + Math.abs(100 * x).toFixed(d);
const f3 = (x) => x.toFixed(3);
const r1 = (x) => +(100 * x).toFixed(1);   // chart values: same rounding as the text
const int = (x) => Math.round(x).toLocaleString("en-US");
const sig = (r, lo = "bss_lo", hi = "bss_hi") => (r[lo] > 0 ? 1 : r[hi] < 0 ? -1 : 0);

const x15 = m("xgb_base", 15), x60 = m("xgb_base", 60), s15 = m("sdgnn_full_poi9", 15), s60 = m("sdgnn_full_poi9", 60);
const nTest = lab(15).rows;
const near60 = NF.find((r) => r.horizon_min === 60 && r.subset.startsWith("near"));
const trShare = Object.fromEntries(HS.map((h) => [h, IMP[h].filter((r) => r.f.startsWith("fw_")).reduce((a, r) => a + r.v, 0)]));

// Paris
const PM = csv("metrics.csv", PR);
const PP = csv("pairwise_vs_base.csv", PR);
const PV = csv("validation.csv", PR);
const PCFG = JSON.parse(fs.readFileSync(PR("config_used.json"), "utf8"));
PCFG.radii = PCFG.radii.map((r) => r.toFixed(1));   // match Python names: 0.3, 0.5, 1.0
const pm = (model, h, subset = "all") => PM.find((r) => r.model === model && r.horizon === h && r.subset === subset);
const pv = (model, h) => PV.find((r) => r.model === model && r.horizon === h);
// traffic radius per horizon = lowest validation log-loss among the radius variants (same rule as Taiwan)
const pRad = Object.fromEntries(HS.map((h) => [h, PCFG.radii.reduce((b, r) =>
  pv(`xgb_traffic_${r}km`, h).val_logloss < pv(`xgb_traffic_${b}km`, h).val_logloss ? r : b)]));
const pp = (model, h, subset = "all") => PP.find((r) => r.model === model && r.horizon === h && r.subset === subset);
const pCov05 = +fs.readFileSync(PR("log.txt"), "utf8").match(/radius 0\.5 km: station-time coverage ([0-9.]+)/)[1];
const pBaseWins = HS.every((h) => PCFG.radii.every((r) => pv("xgb_base", h).val_logloss < pv(`xgb_traffic_${r}km`, h).val_logloss));

// ---------- theme (identical to build_deck.js) ----------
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
pres.title = "Flip prediction at 30 and 60 minutes, and freeway traffic";
pres.subject = "EV charging availability research progress";
const C = pres.SchemeColor;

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
    { text: { text: "Flip prediction · 30/60-minute horizons and traffic", options: { x: 0.6, y: 7.0, w: 8, h: 0.3,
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
const chartBase = (o) => Object.assign({
  showTitle: true, titleFontSize: 15, titleColor: HEX.dk2, showValue: true, dataLabelFontSize: 12, dataLabelColor: HEX.dk1,
  showLegend: true, legendPos: "b", legendFontSize: 13, catAxisLabelFontSize: 13, catAxisLabelColor: HEX.dk1,
  valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" },
}, chartText, o);

// Forest plot of paired BSS (rows: {label, bss, lo, hi, bold}) between px0..px1 inches.
function forest(slide, rows, { vmin, vmax, ticks, y0 = 1.95, dy = 0.62, px0 = 4.4, px1 = 9.8 }) {
  const vx = (v) => px0 + ((100 * v - vmin) / (vmax - vmin)) * (px1 - px0);
  rows.forEach((_, i) => { if (i % 2 === 0) slide.addShape(pres.shapes.RECTANGLE, { x: 0.6, y: y0 + i * dy - 0.13, w: 12.1,
    h: dy, fill: { color: C.background2 }, line: { type: "none" }, objectName: nm("band") }); });
  slide.addShape(pres.shapes.LINE, { x: vx(0), y: y0 - 0.1, w: 0, h: dy * rows.length, line: { color: HEX.accent4, width: 1,
    dashType: "dash" }, objectName: nm("zero-line") });
  ticks.forEach((t) => text(slide, (t > 0 ? "+" : t < 0 ? "−" : "") + Math.abs(t).toFixed(1) + "%", { x: vx(t / 100) - 0.4,
    y: y0 + dy * rows.length - 0.05, w: 0.8, h: 0.3, fontSize: 12, align: "center", color: C.accent4 }));
  rows.forEach((r, i) => {
    const y = y0 + i * dy, s = sig(r, "lo", "hi");
    const col = s > 0 ? C.accent1 : s < 0 ? C.accent3 : C.accent6;
    const hex = s > 0 ? HEX.accent1 : s < 0 ? HEX.accent3 : HEX.accent6;
    text(slide, r.label, { x: 0.75, y, w: 3.6, h: 0.35, fontSize: 14, bold: !!r.bold, valign: "middle" });
    slide.addShape(pres.shapes.LINE, { x: vx(r.lo), y: y + 0.17, w: vx(r.hi) - vx(r.lo), h: 0,
      line: { color: hex, width: 3 }, objectName: nm("ci") });
    dot(slide, vx(r.bss) - 0.11, y + 0.06, 0.22, col);
    text(slide, `${spct(r.bss, 2)} [${spct(r.lo, 2)}, ${spct(r.hi, 2)}]`, { x: 10.0, y, w: 2.6, h: 0.35,
      fontSize: 13, color: s === 0 ? C.accent4 : C.text1, valign: "middle" });
  });
  return y0 + dy * rows.length + 0.35;
}
function forestLegend(slide, y, items) {
  let x = 0.75;
  items.forEach(([col, label, w]) => {
    dot(slide, x, y + 0.04, 0.2, col);
    text(slide, label, { x: x + 0.3, y, w: w - 0.35, h: 0.3, fontSize: 12 });
    x += w;
  });
}

// =====================================================================
// 1. Title
pres.addSection({ title: "Overview" });
let s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Overview" });
s.addText("Looking further ahead: 30- and 60-minute flips", { placeholder: "title" });
s.addText("Research progress: XGBoost vs the best deep model (SDGNN-POI9) at three horizons, whether freeway traffic helps, " +
  "and a replication with city-street traffic in Paris", { placeholder: "body" });
[C.accent1, C.accent1, C.accent2, C.accent2, C.accent3].forEach((c, i) => dot(s, 0.8 + i * 0.55, 1.15, 0.38, c));
text(s, "Test week 18–25 Aug 2026 · follows the 15-minute results deck", { x: 0.8, y: 6.5, w: 9, h: 0.4, fontSize: 14,
  color: C.accent6 });
s.addNotes("This deck continues the 15-minute flip study. Two questions: how do the models do when we predict 30 and 60 " +
  "minutes ahead, and does adding freeway traffic data improve XGBoost?");

// 2. Key results
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Overview" });
s.addText("Longer horizons add skill; traffic does not", { placeholder: "title" });
const stats = [
  [`${spct(x60.bss)}%`, "XGBoost Brier skill at 60 min", `up from ${spct(x15.bss)}% at 15 min (vs historical flip rate)`, C.accent1],
  [`${spct(pw(60).bss)}%`, "XGBoost's paired lead over SDGNN at 60 min", `${spct(pw(15).bss)}% at 15 min; significant at every horizon`, C.accent2],
  [`${spct(tv(15).bss, 2)}%`, "effect of freeway traffic at 15 min", "worse at 15 min; no significant change at 30 or 60 min", C.accent3],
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
  { text: "predicting further ahead is easier relative to the historical rate, and XGBoost stays the best model. " +
    "Freeway traffic adds nothing reliable, and city-street traffic in Paris adds nothing either." },
], { x: 0.6, y: 5.3, w: 12.1, h: 1.1, fontSize: 17 });
s.addNotes("Three headline numbers. Skill relative to the historical baseline grows with the horizon; XGBoost's lead over " +
  "the graph network grows too; and traffic features make the 15-minute model slightly worse, with no reliable gain later.");

// =====================================================================
// 3. Setup
pres.addSection({ title: "Multi-horizon setup" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Multi-horizon setup" });
s.addText("One shared set of test rows for all three horizons", { placeholder: "title" });
s.addChart(pres.charts.BAR, [
  { name: "Test flip rate", labels: HS.map((h) => `${h} min (${int(lab(h).positives)} flips)`), values: HS.map((h) => +(100 * lab(h).pos_rate).toFixed(2)) },
], chartBase({
  x: 0.6, y: 1.5, w: 5.6, h: 5.2, barDir: "col", chartColors: [HEX.accent1], title: "Share of test station-times that flip (%)",
  dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00", showLegend: false, valAxisMinVal: 0, barGapWidthPct: 60,
}));
card(s, 6.6, 1.6, 6.1, 5.1);
text(s, bullets([
  `Labels rebuilt so every row has a fully observed 60-min future: ${int(nTest)} test rows, the same for every horizon`,
  "Historical baseline and XGBoost retuned per horizon on validation",
  `XGBoost keeps lookback ${XC["15"].lookback}; neighbours k = ${HS.map((h) => XC[h].k).join(" / ")} at 15 / 30 / 60 min`,
  "SDGNN-POI9: one survival model with 4 fifteen-minute hazards gives all three horizons; reuses the 15-min tuned config",
  `SDGNN early-stopped at epoch ${SD.best_epoch}; temperature ${SD.temperature.toFixed(3)} (already calibrated)`,
]), { x: 6.9, y: 1.85, w: 5.5, h: 4.7, fontSize: 15 });
s.addNotes("Flips get roughly twice as common with each doubling of the horizon. Because every row needs its full hour of " +
  "future observed, all three horizons are scored on identical station-times, so they can be compared directly.");

// =====================================================================
// 4. BSS by horizon
pres.addSection({ title: "Horizon results" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Horizon results" });
s.addText("Skill over the historical rate grows with the horizon", { placeholder: "title" });
["all", "busiest20"].forEach((sub, j) => {
  s.addChart(pres.charts.BAR, [
    { name: "XGBoost", labels: HS.map((h) => `${h} min`), values: HS.map((h) => r1(m("xgb_base", h, sub).bss)) },
    { name: "SDGNN-POI9", labels: HS.map((h) => `${h} min`), values: HS.map((h) => r1(m("sdgnn_full_poi9", h, sub).bss)) },
  ], chartBase({
    x: 0.6 + j * 6.15, y: 1.4, w: 5.95, h: 4.3, barDir: "col", barGrouping: "clustered",
    chartColors: [HEX.accent1, HEX.accent2], title: `Brier skill vs historical (%), ${sub === "all" ? "all stations" : "busiest 20%"}`,
    dataLabelPosition: "outEnd", dataLabelFormatCode: "+0.0", valAxisMinVal: 0, valAxisMaxVal: 7, barGapWidthPct: 60,
  }));
});
const ciTxt = (r) => `${spct(r.bss)}% [${spct(r.bss_lo)}, ${spct(r.bss_hi)}]`;
text(s, [
  { text: "95% CIs, all stations", options: { bold: true, color: C.text2, breakLine: true } },
  ...HS.map((h, i) => ({ text: `${h} min: XGBoost ${ciTxt(m("xgb_base", h))} · SDGNN ${ciTxt(m("sdgnn_full_poi9", h))}`,
    options: { breakLine: i < HS.length - 1 } })),
], { x: 0.6, y: 5.95, w: 12.1, h: 0.9, fontSize: 12, color: C.accent4 });
s.addNotes("Both models beat the historical flip rate at every horizon. XGBoost's skill rises from about 3 to 5 percent; " +
  "at the busiest stations from about 4 to 6 percent. SDGNN's skill stops growing after 30 minutes at the busiest stations.");

// 5. PR-AUC
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Horizon results" });
s.addText("PR-AUC rises mostly because flips become common", { placeholder: "title" });
s.addChart(pres.charts.LINE, [
  { name: "XGBoost", labels: HS.map((h) => `${h} min`), values: HS.map((h) => +m("xgb_base", h).pr_auc.toFixed(3)) },
  { name: "SDGNN-POI9", labels: HS.map((h) => `${h} min`), values: HS.map((h) => +m("sdgnn_full_poi9", h).pr_auc.toFixed(3)) },
  { name: "Historical rate", labels: HS.map((h) => `${h} min`), values: HS.map((h) => +m("historical", h).pr_auc.toFixed(3)) },
], chartBase({
  x: 0.6, y: 1.45, w: 7.4, h: 5.3, chartColors: [HEX.accent1, HEX.accent2, HEX.accent6], title: "PR-AUC, all stations",
  lineSize: 2, lineDataSymbol: "circle", lineDataSymbolSize: 9, showValue: false,
  valAxisHidden: false, valAxisLabelFontSize: 12, valAxisLabelColor: HEX.accent4, valAxisLabelFormatCode: "0.00",
  valGridLine: { color: "DCE5E4", size: 0.75 }, valAxisMinVal: 0, valAxisMaxVal: 0.3, valAxisMajorUnit: 0.05,
}));
card(s, 8.4, 1.6, 4.3, 5.1);
text(s, "XGBoost lift over a random guess", { x: 8.7, y: 1.85, w: 3.8, h: 0.4, fontSize: 17, bold: true, color: C.text2 });
HS.forEach((h, i) => {
  const r = m("xgb_base", h), y = 2.5 + i * 1.05;
  text(s, `${Math.round(r.pr_auc / r.pos_rate)}×`, { x: 8.7, y, w: 1.4, h: 0.7, fontSize: 36, bold: true, color: C.accent1,
    valign: "middle" });
  text(s, `${h} min: PR-AUC ${f3(r.pr_auc)} vs base rate ${pct(r.pos_rate, 2)}%`, { x: 10.15, y: y + 0.05, w: 2.4, h: 0.65,
    fontSize: 13, valign: "middle" });
});
text(s, "Absolute ranking quality improves, but the advantage over chance shrinks as the horizon grows.",
  { x: 8.7, y: 5.75, w: 3.8, h: 0.8, fontSize: 13, color: C.accent4 });
s.addNotes("PR-AUC must be read against the base rate. It roughly doubles from 15 to 60 minutes, but the flip rate more than " +
  "triples, so the lift over random ranking falls. Longer horizons are easier mostly because there is more to find.");

// 6. Paired XGB vs SDGNN
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Horizon results" });
s.addText("XGBoost's lead over SDGNN widens with the horizon", { placeholder: "title" });
text(s, "BSS of XGBoost with SDGNN-POI9 as the reference (%, paired on identical rows, 95% day-block bootstrap CI)",
  { x: 0.6, y: 1.4, w: 12.1, h: 0.35, fontSize: 13, color: C.accent4 });
const fRows = [];
HS.forEach((h) => ["all", "busiest20"].forEach((sub) => {
  const r = pw(h, sub);
  fRows.push({ label: `${h} min · ${sub === "all" ? "all stations" : "busiest 20%"}`, bss: r.bss, lo: r.bss_lo, hi: r.bss_hi });
}));
let yEnd = forest(s, fRows, { vmin: -0.5, vmax: 6, ticks: [0, 2, 4, 6] });
forestLegend(s, yEnd + 0.15, [[C.accent1, "CI above 0: XGBoost reliably better", 4.2]]);
s.addNotes("A direct paired comparison on the same rows. Every interval is well above zero, and the gap grows from about two " +
  "percent at 15 minutes to almost three percent at 60, and to four percent at the busiest stations.");

// 7. Calibration
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Horizon results" });
s.addText("Both models stay calibrated at every horizon", { placeholder: "title" });
s.addImage({ path: R("calibration_by_horizon_deck.png"), x: 0.6, y: 1.5, w: 12.1, h: 12.1 * 520 / 1560,
  altText: "Test calibration curves of XGBoost and SDGNN-POI9 at 15, 30 and 60 minutes on log axes; both follow the diagonal" });
HS.forEach((h, i) => {
  const x = 0.6 + i * 4.1;
  card(s, x, 5.75, 3.8, 1.0);
  text(s, `${h} min`, { x: x + 0.25, y: 5.85, w: 1.0, h: 0.8, fontSize: 18, bold: true, color: C.text2, valign: "middle" });
  text(s, `ECE  XGBoost ${m("xgb_base", h).ece.toFixed(5)}\n        SDGNN ${m("sdgnn_full_poi9", h).ece.toFixed(5)}`,
    { x: x + 1.3, y: 5.85, w: 2.4, h: 0.8, fontSize: 13, valign: "middle" });
});
s.addNotes("Predicted probabilities match observed flip rates at all three horizons, so both can be used directly as risks " +
  "in the recommender. Expected calibration error stays below one percentage point.");

// 8. Caveat
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Horizon results" });
s.addText("Caveat: one model for all horizons costs SDGNN", { placeholder: "title" });
const rsRows = [["XGBoost — original", "XGBoost, 15-min model"], ["XGBoost — K=4", "XGBoost, this run"],
  ["SDGNN-POI9 — original", "SDGNN, 15-min model"], ["SDGNN-POI9 — K=4", "SDGNN, 3-horizon model"]];
s.addChart(pres.charts.BAR, [
  { name: "BSS at 15 min", labels: rsRows.map((r) => r[1]), values: rsRows.map((r) => r1(rs(r[0]).bss)) },
], chartBase({
  x: 0.6, y: 1.45, w: 7.0, h: 5.3, barDir: "bar", catAxisOrientation: "maxMin", showLegend: false,
  chartColors: [HEX.accent1, HEX.accent1, HEX.accent2, HEX.accent2], title: "15-min Brier skill vs historical (%), same test rows",
  dataLabelPosition: "outEnd", dataLabelFormatCode: "+0.0", valAxisMinVal: 0, valAxisMaxVal: 4, barGapWidthPct: 50,
}));
card(s, 8.0, 1.6, 4.7, 5.1);
text(s, [
  { text: "What happened", options: { bold: true, color: C.text2, breakLine: true, fontSize: 17 } },
  ...bullets([
    `The original 15-min SDGNN keeps ${spct(rs("SDGNN-POI9 — original").bss)}% on the new rows, so the row set is not the cause`,
    `The 3-horizon SDGNN reaches only ${spct(rs("SDGNN-POI9 — K=4").bss)}%: one loss shared by four hazards, stopped at epoch ${SD.best_epoch}`,
    "Its 30/60-min numbers may be on the low side too",
    "The conclusion holds: even the best 15-min SDGNN is well behind XGBoost",
  ]),
], { x: 8.3, y: 1.85, w: 4.1, h: 4.7, fontSize: 15 });
s.addNotes("To separate a row-set effect from a training effect, the original 15-minute models were re-scored on exactly the new " +
  "rows. The drop comes from training one survival model for all horizons. A per-horizon SDGNN is a cheap follow-up.");

// =====================================================================
// 9. Traffic sources
pres.addSection({ title: "Freeway traffic" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Freeway traffic" });
s.addText("Only freeway traffic exists for the study window", { placeholder: "title" });
const srcs = [
  [C.accent1, "✓", "Freeway Bureau archive (used)", "tisvcloud.freeway.gov.tw · 1-min detector speed, occupancy and volume; public, " +
    `complete except ${COV.missing_snapshots} of ${int(COV.snapshots)} five-minute snapshots`],
  [C.accent3, "✕", "TDX historical API, city roads", "Returns no data from about 17 Jun to 30 Aug 2026, which covers the whole window"],
  [C.accent3, "✕", "City open data (Taipei etc.)", "Real-time feeds only; no archive to download"],
];
srcs.forEach(([col, mark, h, d], i) => {
  const y = 1.6 + i * 1.7;
  card(s, 0.6, y, 6.4, 1.5);
  dot(s, 0.85, y + 0.45, 0.6, col, mark, C.background1, 20);
  text(s, h, { x: 1.65, y: y + 0.2, w: 5.1, h: 0.4, fontSize: 17, bold: true, color: C.text2 });
  text(s, d, { x: 1.65, y: y + 0.65, w: 5.1, h: 0.75, fontSize: 13 });
});
const kms = ["0.5", "1", "2", "3", "5"];
s.addChart(pres.charts.BAR, [
  { name: "All stations", labels: kms.map((k) => `≤ ${k} km`), values: kms.map((k) => +(100 * COV.within_km[k].all).toFixed(1)) },
  { name: "Busiest 20%", labels: kms.map((k) => `≤ ${k} km`), values: kms.map((k) => +(100 * COV.within_km[k].busiest20).toFixed(1)) },
], chartBase({
  x: 7.3, y: 1.45, w: 5.4, h: 5.3, barDir: "col", barGrouping: "clustered", chartColors: [HEX.accent4, HEX.accent2],
  title: "Stations with a freeway detector within … (%)", dataLabelPosition: "outEnd", dataLabelFormatCode: "0",
  dataLabelFontSize: 11, valAxisMinVal: 0, valAxisMaxVal: 100, barGapWidthPct: 40,
}));
s.addNotes("City-road traffic would be the more relevant signal, but none is archived for July and August 2026. The freeway " +
  "archive is complete. Only about one station in five has a freeway detector within one kilometre.");

// 10. Features + validation
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Freeway traffic" });
s.addText("Validation already said no: every radius is worse", { placeholder: "title" });
s.addChart(pres.charts.BAR, [
  { name: "Validation log-loss", labels: SEL.map((r) => (r.radius_km === 0 ? "no traffic" : `${r.radius_km} km`)),
    values: SEL.map((r) => +r.val_logloss.toFixed(5)) },
], chartBase({
  x: 0.6, y: 1.45, w: 6.6, h: 5.3, barDir: "col", showLegend: false,
  chartColors: SEL.map((r) => (r.radius_km === 0 ? HEX.accent1 : HEX.accent6)),
  title: "Validation log-loss, 15 min (lower is better; axis zoomed)", dataLabelPosition: "outEnd",
  dataLabelFormatCode: "0.00000", dataLabelFontSize: 11, valAxisMinVal: 0.0159, valAxisMaxVal: 0.01618, barGapWidthPct: 50,
}));
card(s, 7.6, 1.6, 5.1, 5.1);
text(s, [
  { text: "Features per station", options: { bold: true, color: C.text2, breakLine: true, fontSize: 17 } },
  ...bullets([
    "Detectors within radius R (up to 8, both directions)",
    "Mean of snapshots 5, 10 and 15 min before t: speed, minimum speed, volume, occupancy",
    "Change over the last hour, and difference from the station's training-period usual for that slot",
    "Distance to nearest detector and detector count",
    "Same XGBoost settings as the base model; traffic is the only change",
  ], { fontSize: 14 }),
], { x: 7.9, y: 1.85, w: 4.5, h: 4.7, fontSize: 14 });
s.addNotes(`R was chosen on validation. Every radius made validation log-loss worse than no traffic, and larger radii were ` +
  `worse still. The least harmful, ${COV.radius_km} km, went to the test week.`);

// 11. Test result
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Freeway traffic" });
s.addText("On the test week, traffic hurts at 15 min, neutral later", { placeholder: "title" });
text(s, "BSS of XGBoost + traffic with base XGBoost as the reference (%, paired on identical rows, 95% CI)",
  { x: 0.6, y: 1.4, w: 12.1, h: 0.35, fontSize: 13, color: C.accent4 });
const tRows = [];
HS.forEach((h) => ["all", "busiest20"].forEach((sub) => {
  const r = tv(h, sub);
  tRows.push({ label: `${h} min · ${sub === "all" ? "all stations" : "busiest 20%"}`, bss: r.bss, lo: r.bss_lo, hi: r.bss_hi });
}));
tRows.push({ label: `60 min · within ${COV.radius_km} km of freeway`, bss: near60.bss_traffic_vs_base, lo: near60.lo,
  hi: near60.hi, bold: true });
yEnd = forest(s, tRows, { vmin: -1.2, vmax: 1.6, ticks: [-1, -0.5, 0, 0.5, 1, 1.5], dy: 0.56 });
forestLegend(s, yEnd + 0.1, [[C.accent3, "CI below 0: worse", 2.6], [C.accent6, "CI includes 0: no change", 3.3],
  [C.accent1, "CI above 0: better", 2.6]]);
s.addNotes("Traffic is slightly but reliably worse at 15 minutes and indistinguishable from the base model at 30 and 60. The " +
  "single positive result, near-freeway stations at 60 minutes, is one of six subset tests, so treat it as a hint, not a finding.");

// 12. Why
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Freeway traffic" });
s.addText("The model uses location, not live traffic", { placeholder: "title" });
s.addChart(pres.charts.BAR, [
  { name: "Traffic features' share of total gain", labels: HS.map((h) => `${h} min`), values: HS.map((h) => +(100 * trShare[h]).toFixed(1)) },
], chartBase({
  x: 0.6, y: 1.45, w: 5.4, h: 5.3, barDir: "col", showLegend: false, chartColors: [HEX.accent4],
  title: "Traffic features' share of XGBoost gain (%)", dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0",
  valAxisMinVal: 0, valAxisMaxVal: 15, barGapWidthPct: 60,
}));
const why = [
  ["Static features dominate", `Top traffic feature at every horizon: detector count (${pct(IMP[60].find((r) => r.f === "fw_n_vd").v)}% of gain at 60 min), which marks location`],
  ["Few stations are covered", `${pct(COV.within_km["1"].all, 0)}% of stations have a detector within ${COV.radius_km} km; the rest get no signal`],
  ["Wrong roads", "Drivers reach most chargers from city streets; freeway flow says little about them"],
  ["Already captured", "The station's own recent occupancy reflects the demand that traffic would signal"],
];
why.forEach(([h, d], i) => {
  const y = 1.6 + i * 1.3;
  card(s, 6.4, y, 6.3, 1.15);
  dot(s, 6.65, y + 0.3, 0.55, C.accent4, i + 1, C.background1, 18);
  text(s, h, { x: 7.45, y: y + 0.12, w: 5.05, h: 0.38, fontSize: 16, bold: true, color: C.text2 });
  text(s, d, { x: 7.45, y: y + 0.5, w: 5.05, h: 0.6, fontSize: 13 });
});
s.addNotes("Traffic features take a small share of the model's splits, and the most-used ones are static. The dynamic traffic " +
  "features, such as hour-on-hour change or departure from usual, are barely used.");

// =====================================================================
// 13. Paris setup
pres.addSection({ title: "Paris replication" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Paris replication" });
s.addText("Paris: a second city with city-street traffic", { placeholder: "title" });
const pCov = [
  ["91", "Belib' stations × 3 plugs", "15-min status, 3 Jul 2020 – 18 Feb 2021 (Zenodo 10.5281/zenodo.8280566)"],
  ["3,307", "permanent loop counters", "City of Paris, hourly flow and road occupancy on city streets"],
  [`${pct(pCov05, 0)}%`, "station-times with a counter ≤ 0.5 km", `vs ${pct(COV.within_km["1"].all, 0)}% of Taiwan stations with a freeway detector ≤ 1 km`],
];
pCov.forEach(([big, label, sub], i) => {
  const y = 1.55 + i * 1.75;
  card(s, 0.6, y, 6.2, 1.55);
  text(s, big, { x: 0.85, y: y + 0.2, w: 2.1, h: 1.1, fontSize: 40, bold: true, color: C.accent1, valign: "middle" });
  text(s, label, { x: 3.0, y: y + 0.22, w: 3.6, h: 0.45, fontSize: 16, bold: true, color: C.text2 });
  text(s, sub, { x: 3.0, y: y + 0.7, w: 3.6, h: 0.75, fontSize: 13 });
});
card(s, 7.2, 1.55, 5.5, 5.25);
text(s, [
  { text: "Same pipeline as Taiwan", options: { bold: true, color: C.text2, breakLine: true, fontSize: 17 } },
  ...bullets([
    "Same label rule, features, historical baseline, XGBoost settings and paired bootstrap",
    "FULL = no free plug and ≥ 1 car connected; outages and > 24 h FULL runs excluded",
    "Split: train Jul–Dec 2020, validation 1–24 Jan, test 25 Jan – 18 Feb 2021",
    "Traffic within 0.3 / 0.5 / 1 km: level, 1-h change, departure from usual; radius chosen on validation",
    "Leak fixed: only counting hours that ended by t (the released join used up to 45 min of future traffic)",
  ], { fontSize: 14 }),
], { x: 7.5, y: 1.8, w: 4.9, h: 4.9, fontSize: 14 });
s.addNotes("Taiwan only has freeway traffic for the study window, and most chargers are not near a freeway. Paris has a public " +
  "archive of city-street loop counters next to almost every Belib' station, so it tests the stronger version of the question: " +
  "does traffic on the streets around the charger help? The Taiwan pipeline was reused unchanged.");

// 14. Paris skill by horizon, next to Taiwan
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Paris replication" });
s.addText("Paris confirms the horizon pattern", { placeholder: "title" });
s.addChart(pres.charts.BAR, [
  { name: "Taiwan (2,837 stations)", labels: HS.map((h) => `${h} min`), values: HS.map((h) => r1(m("xgb_base", h).bss)) },
  { name: "Paris (91 stations)", labels: HS.map((h) => `${h} min`), values: HS.map((h) => r1(pm("xgb_base", h).bss)) },
], chartBase({
  x: 0.6, y: 1.45, w: 7.0, h: 5.3, barDir: "col", barGrouping: "clustered", chartColors: [HEX.accent4, HEX.accent1],
  title: "XGBoost Brier skill vs historical (%), all stations", dataLabelPosition: "outEnd", dataLabelFormatCode: "+0.0",
  valAxisMinVal: 0, valAxisMaxVal: 10, barGapWidthPct: 60,
}));
card(s, 8.0, 1.6, 4.7, 5.1);
text(s, "Paris test period", { x: 8.3, y: 1.85, w: 4.1, h: 0.4, fontSize: 17, bold: true, color: C.text2 });
HS.forEach((h, i) => {
  const r = pm("xgb_base", h), y = 2.45 + i * 1.15;
  text(s, `${h} min`, { x: 8.3, y, w: 1.1, h: 0.9, fontSize: 18, bold: true, color: C.accent1, valign: "middle" });
  text(s, `BSS ${spct(r.bss)}% [${spct(r.bss_lo)}, ${spct(r.bss_hi)}]\nPR-AUC ${f3(r.pr_auc)} vs ${f3(pm("historical", h).pr_auc)} ` +
    `historical · ${int(r.positives)} flips`, { x: 9.45, y, w: 3.1, h: 0.9, fontSize: 13, valign: "middle" });
});
text(s, "Same shape as Taiwan: more skill over the historical rate at longer horizons.",
  { x: 8.3, y: 5.95, w: 4.1, h: 0.6, fontSize: 13, color: C.accent4 });
s.addNotes("XGBoost without traffic beats the historical flip rate in Paris at every horizon, and the skill grows with the " +
  "horizon as it does in Taiwan. Paris is a small network, 91 stations, with a 25-day test period, so its intervals are wider.");

// 15. Paris traffic test
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Paris replication" });
s.addText("City-street traffic adds nothing either", { placeholder: "title" });
text(s, "BSS of XGBoost + Paris traffic with base XGBoost as the reference (%, paired on identical rows, 95% CI; " +
  "radius chosen on validation)", { x: 0.6, y: 1.4, w: 12.1, h: 0.35, fontSize: 13, color: C.accent4 });
const pRows = [];
HS.forEach((h) => ["all", "busiest20"].forEach((sub) => {
  const r = pp(`xgb_traffic_${pRad[h]}km`, h, sub);
  pRows.push({ label: `${h} min · ${sub === "all" ? "all stations" : "busiest 20%"} · ${pRad[h]} km`, bss: r.bss, lo: r.lo, hi: r.hi });
}));
yEnd = forest(s, pRows, { vmin: -1.2, vmax: 1.6, ticks: [-1, -0.5, 0, 0.5, 1, 1.5], dy: 0.56 });
forestLegend(s, yEnd + 0.1, [[C.accent3, "CI below 0: worse", 2.6], [C.accent6, "CI includes 0: no change", 3.3],
  [C.accent1, "CI above 0: better", 2.6]]);
text(s, (pBaseWins ? "Validation picked the no-traffic model at every horizon. " : "") +
  `Weather: ${HS.map((h) => `${spct(pp("xgb_weather", h).bss, 2)}%`).join(" / ")} at 15 / 30 / 60 min, all CIs include 0.`,
  { x: 0.6, y: yEnd + 0.55, w: 12.1, h: 0.35, fontSize: 13, color: C.accent4 });
s.addNotes("Same test as the Taiwan freeway slide, on the same scale. Every interval includes zero, and the estimates drift " +
  "below zero at 60 minutes, where traffic should help most. Traffic features take about 3% of XGBoost's gain, so the model " +
  "uses them, but the splits do not carry over to new days. Two cities, two kinds of traffic, same answer.");

// =====================================================================
// 16. Conclusion
pres.addSection({ title: "Conclusion" });
s = pres.addSlide({ masterName: "CLOSING_DARK", sectionTitle: "Conclusion" });
s.addText("Conclusions and next steps", { placeholder: "title" });
text(s, "What we learned", { x: 0.6, y: 1.55, w: 5.8, h: 0.5, fontSize: 22, bold: true, color: C.accent5 });
text(s, bullets([
  `Predicting 60 min ahead gives the most skill over history (${spct(x60.bss)}% vs ${spct(x15.bss)}% at 15 min)`,
  "XGBoost remains the best model at every horizon; its lead over SDGNN grows",
  "Both models are calibrated, so P(full) can feed the recommender directly",
  "Freeway traffic adds no reliable gain; city traffic is not archived for this window",
  "Paris replication: city-street traffic next to every station adds nothing either",
]), { x: 0.6, y: 2.2, w: 5.8, h: 4.4, fontSize: 16, color: C.background1 });
text(s, "Next steps", { x: 6.9, y: 1.55, w: 5.8, h: 0.5, fontSize: 22, bold: true, color: C.accent5 });
const nxt = [
  "Match the horizon to each user's travel time to the station in the recommender",
  "Optional: train one SDGNN per horizon to confirm the gap is not a training artefact",
  "Drop traffic from the model: two cities show no gain, so new traffic logging is low priority",
  "Re-test on a longer, more varied period with several seeds",
];
nxt.forEach((t, i) => {
  dot(s, 6.9, 2.25 + i * 1.05, 0.48, C.accent1, i + 1, C.background1, 16);
  text(s, t, { x: 7.6, y: 2.2 + i * 1.05, w: 5.1, h: 0.9, fontSize: 16, color: C.background1 });
});
s.addNotes("The recommender should ask for P(full by the time I arrive), so the horizon should follow the travel time. " +
  "XGBoost without traffic is the model to deploy; the Paris replication makes the no-traffic result hold beyond freeways.");

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
