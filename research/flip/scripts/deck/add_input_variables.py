"""Insert two slides explaining the model input variables (names as in src/features.py and src/sdgnn_data.py).

    .venv/Scripts/python.exe scripts/deck/add_input_variables.py [deck.pptx]

Edits the (hand-edited) deck in place, after the SDGNN architecture slide; other slides are untouched.
The variable lists are checked against the code/outputs so the slide cannot drift from what was trained.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.enum.dml import MSO_THEME_COLOR as TC
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.osm import CATS8, CATS9            # noqa: E402
from src.sdgnn_data import DYN, WEATHER      # noqa: E402

DECK = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "flip_prediction_results.pptx"
AFTER_TITLE = "SDGNN combines a fixed and a learned station graph"
XGB, SDG = "XGBoost", "SDGNN"

# ---- consistency checks against what was actually trained ----
xgb_feats = set(pd.read_csv(ROOT / "results" / "xgb_base_importance_15.csv").iloc[:, 0])
choice = json.loads((ROOT / "results" / "xgb_base_choice.json").read_text())["15"]
L, K = choice["lookback"], choice["k"]
lag_names = {f"free_lag{i}" for i in range(1, L + 1)} | {f"full_lag{i}" for i in range(1, L + 1)}
static = pd.read_parquet(ROOT / "data" / "station_static.parquet")
ctypes = [c for c in static.columns if c.startswith("ctype_")]

GROUPS = [
    # slide 1: the station's own recent state
    ("Current occupancy", [XGB, SDG],
     ["free", "free_ratio", "charging_ratio", "broken_ratio", "total"],
     "free · free_ratio · charging_ratio · broken_ratio · total",
     "Free chargers now; share of chargers that are free, charging, or faulty/offline; number of chargers."),
    ("Recent history (last hour)", [XGB, SDG],
     sorted(lag_names) + ["delta1", f"delta{L}", "win_min_free", "win_n_changes", "win_frac_full"],
     f"free_lag1–{L} · full_lag1–{L} · delta1 · delta{L} · win_min_free · win_n_changes · win_frac_full",
     f"Free chargers and “was full” 15–{15 * L} min ago, the change since then, and the last hour's minimum free, "
     f"number of changes and share of time full. SDGNN reads these {L} steps directly as its input window."),
    ("Time since and feed quality", [XGB, SDG],
     ["time_since_change", "time_since_full", "age_h_log"],
     "time_since_change · time_since_full · age_h_log · observed · oos",
     "15-min steps since the free count last changed and since the station was last full; hours since the "
     "operator's last update (log); whether a reading arrived; out-of-service flag (SDGNN only)."),
    ("Calendar", [XGB, SDG],
     ["hour", "dow", "tod_sin", "tod_cos", "dow_sin", "dow_cos", "weekend", "holiday"],
     "hour · dow · tod_sin/cos · dow_sin/cos · weekend · holiday",
     "Hour and weekday, also as smooth cyclic codes so 23:45 sits next to 00:00; weekend flag; Taiwan "
     "public-holiday flag (no holiday fell in the data window)."),
    # slide 2: context around the station
    ("Neighbouring stations", [XGB],
     ["nb_mean_free_ratio", "nb_min_free_ratio", "nb_frac_full", "nb_mean_delta1", "nb1_free_ratio",
      "nb1_dist_km", "nb_mean_dist_km"],
     "nb_mean/min_free_ratio · nb_frac_full · nb_mean_delta1 · nb1_free_ratio · nb1/nb_mean_dist_km",
     f"The {K} nearest stations: mean and lowest share free, share full, recent change, the nearest one's share "
     "free, and distances. SDGNN uses its road-distance graph instead."),
    ("Station attributes", [XGB, SDG],
     ["spaces", "cost", "parking_cost", "city_code"],
     "spaces · cost · parking_cost · city_code · ctype_*",
     "Parking spaces, charging price, parking fee and city. SDGNN also gets the usual number of chargers and the "
     "connector-type mix (ctype_*), a stand-in for charger power, which the feed lacks."),
    ("Weather (CWA, via CODiS)", [SDG],
     WEATHER,
     " · ".join(WEATHER),
     "Air temperature (°C) and hourly rainfall (mm, log-scaled) from the nearest weather station and rain gauge, "
     "taken 15 min before t so no future value is used; flags mark missing readings."),
    ("Points of interest (OSM)", [SDG],
     [],
     "poi8 · poi9",
     f"Dominant place type within 300 m: {', '.join(CATS8[:-1])} or {CATS8[-1]}; POI-9 adds "
     f"{CATS9[-2]}. SDGNN embeds it as 8 numbers."),
]
# every XGBoost feature must be described exactly once, and nothing else may be claimed for XGBoost
claimed = {v for g in GROUPS if XGB in g[1] for v in g[2] if v in xgb_feats}
assert claimed == xgb_feats, f"XGBoost features not covered: {xgb_feats - claimed}"
for v in ["observed", "oos"] + WEATHER:
    assert v in DYN + WEATHER, v
assert "rain_log" in WEATHER and ctypes, "unexpected SDGNN inputs"

# ---------------- deck ----------------
prs = Presentation(DECK)


def title_of(s):
    return next((sh.text_frame.text for sh in s.shapes if sh.is_placeholder and sh.has_text_frame
                 and sh.placeholder_format.type == 1), "")


titles = [title_of(s) for s in prs.slides]
TITLES = ["Inputs (1/2): the station's own recent state", "Inputs (2/2): context around the station"]
assert not set(TITLES) & set(titles), "input-variable slides already present"
assert AFTER_TITLE in titles, "anchor slide not found"
layout = next(l for l in prs.slide_layouts if l.name == "CONTENT")


def plain(shape):
    st = shape._element.find(qn("p:style"))
    if st is not None:
        shape._element.remove(st)
    return shape


def rrect(slide, x, y, w, h, color):
    s = plain(slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)))
    s.adjustments[0] = min(0.5, 0.12 / min(w, h))
    s.fill.solid(); s.fill.fore_color.theme_color = color
    s.line.fill.background()
    return s


def text(slide, x, y, w, h, runs, size=14, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, font=None):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True; tf.auto_size = MSO_AUTO_SIZE.NONE; tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]; p.alignment = align
    for t, o in runs:
        r = p.add_run(); r.text = t
        r.font.size = Pt(o.get("size", size)); r.font.bold = o.get("bold", False)
        r.font.color.theme_color = o.get("color", TC.TEXT_1)
        if o.get("font", font):
            r.font.name = o.get("font", font)
    return tb


def chip(slide, x, y, label):
    c = rrect(slide, x, y, 0.95, 0.3, TC.ACCENT_2 if label == XGB else TC.ACCENT_1)
    tf = c.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = label
    r.font.size = Pt(11); r.font.bold = True; r.font.color.theme_color = TC.BACKGROUND_1


def notes_for(slide, txt):
    notes = slide.notes_slide
    if notes.notes_text_frame is None:
        src = next(s for s in prs.slides if s.has_notes_slide and s.notes_slide.notes_text_frame is not None).notes_slide
        body = next(sh for sh in src.shapes if sh.is_placeholder and sh.placeholder_format.type == 2)
        notes.shapes._spTree.append(copy.deepcopy(body._element))
    notes.notes_text_frame.text = txt


FOOT = ("Every input uses only information available at time t; scaling is fit on training data only. "
        "XGBoost +weather / +POI runs are still pending, so weather and POI currently enter SDGNN only.")
NOTES = [
    "These are the variables describing the station itself. The strongest XGBoost inputs were win_min_free and "
    "win_frac_full, the last hour's minimum free chargers and share of time full, followed by free.",
    "These variables describe the station's surroundings. XGBoost sees neighbours as summary columns; SDGNN sees them "
    "through its graph. Weather and POI are SDGNN inputs; the matching XGBoost ablations are pending.",
]
new_slides = []
for k in range(2):
    slide = prs.slides.add_slide(layout)
    new_slides.append(slide)
    r = next(sh for sh in slide.placeholders if sh.placeholder_format.type == 1).text_frame.paragraphs[0].add_run()
    r.text = TITLES[k]; r.font.size = Pt(34); r.font.bold = True; r.font.color.theme_color = TC.TEXT_2
    for i, (head, used, _, names, desc) in enumerate(GROUPS[4 * k: 4 * k + 4]):
        x, y, w, h = 0.6 + (i % 2) * 6.15, 1.45 + (i // 2) * 2.6, 5.95, 2.45
        rrect(slide, x, y, w, h, TC.BACKGROUND_2)
        text(slide, x + 0.25, y + 0.18, w - 0.6 - 1.05 * len(used), 0.4, [(head, {"bold": True, "size": 17, "color": TC.TEXT_2})],
             anchor=MSO_ANCHOR.MIDDLE)
        for j, u in enumerate(reversed(used)):
            chip(slide, x + w - 0.25 - 0.95 - j * 1.05, y + 0.23, u)
        text(slide, x + 0.25, y + 0.7, w - 0.5, 0.62, [(names, {"size": 12, "color": TC.ACCENT_4, "bold": True})],
             font="Courier New")
        text(slide, x + 0.25, y + 1.35, w - 0.5, 1.0, [(desc, {})], size=14)
    text(slide, 0.6, 6.62, 12.1, 0.35, [(FOOT, {"color": TC.ACCENT_4})], size=11)
    notes_for(slide, NOTES[k])

# ---------------- order and section ----------------
ids = prs.slides._sldIdLst
anchor = ids[titles.index(AFTER_TITLE)]
ns14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
sec = next((e for e in prs.part._element.iter(f"{{{ns14}}}sldId") if e.get("id") == anchor.get("id")), None)
prev, prev_sec = anchor, sec
for slide in new_slides:
    rid = prs.part.relate_to(slide.part, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide")
    e = next(x for x in ids if x.rId == rid)
    ids.remove(e); prev.addnext(e); prev = e
    if prev_sec is not None:
        ne = copy.deepcopy(prev_sec); ne.set("id", e.get("id")); prev_sec.addnext(ne); prev_sec = ne

prs.save(DECK)
print(f"✅ inserted {TITLES} after '{AFTER_TITLE}' -> {DECK}")
print(f"   XGBoost features covered: {len(claimed)}/{len(xgb_feats)}; SDGNN dynamic inputs {len(DYN)} + weather {len(WEATHER)}")
