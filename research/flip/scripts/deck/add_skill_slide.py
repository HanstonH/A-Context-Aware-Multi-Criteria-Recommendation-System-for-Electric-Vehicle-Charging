"""Insert the "why skill, not accuracy" slide into the (hand-edited) results deck, after the task slide.

    .venv/Scripts/python.exe scripts/deck/add_skill_slide.py [deck.pptx]

Edits the deck in place and keeps every other slide as the user left it. Numbers come from
results/final_metrics.csv and from the earlier notebook's saved outputs (AI/Algorithm/prediction_model.ipynb).
"""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor  # noqa: F401  (kept for manual tweaks)
from pptx.enum.dml import MSO_THEME_COLOR as TC
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
DECK = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "flip_prediction_results.pptx"
TITLE = "Inspired by weather forecasting: measure skill"
AFTER_TITLE = "The task: will a station fill up within 15 minutes?"

# ---------------- numbers ----------------
m = pd.read_csv(ROOT / "results" / "final_metrics.csv").set_index(["model", "subset"])
hist, xgb = m.loc[("historical", "all")], m.loc[("xgb_base", "all")]
base = xgb.pos_rate                                   # P(flip) on test; Brier of the "never flips" forecast
stay = 1 - base
bss_never_xgb = 1 - xgb.brier / base                  # skill vs persistence ("stays available")
bss_hist_xgb = xgb.bss                                 # skill vs historical flip rate (main reference)

nb = json.loads((ROOT.parents[1] / "AI" / "Algorithm" / "prediction_model.ipynb").read_text(encoding="utf-8"))
outs = "\n".join("".join(o["text"]) if "text" in o else "".join(o.get("data", {}).get("text/plain", ""))
                 for c in nb["cells"] for o in c.get("outputs", []))
naive_f1 = float(re.search(r"Naive F1 \(predict current availability\): ([0-9.]+)", outs).group(1))
xgb_f1 = float(re.search(r"15min\s+15\s+\d+\s+XGBoost\s+([0-9.]+)", outs).group(1))

# ---------------- helpers ----------------
prs = Presentation(DECK)
titles = [next((sh.text_frame.text for sh in s.shapes if sh.is_placeholder and sh.has_text_frame
                and sh.placeholder_format.type == 1), "") for s in prs.slides]
assert TITLE not in titles, "skill slide already present"
assert AFTER_TITLE in titles, "task slide not found"
layout = next(l for l in prs.slide_layouts if l.name == "CONTENT")
slide = prs.slides.add_slide(layout)
n_shape = 0


def plain(shape):
    """Drop python-pptx's theme style so shapes look like the rest of the deck (no outline/shadow)."""
    st = shape._element.find(qn("p:style"))
    if st is not None:
        shape._element.remove(st)
    return shape


def card(x, y, w, h):
    s = plain(slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)))
    s.adjustments[0] = 0.12 / min(w, h)
    s.fill.solid(); s.fill.fore_color.theme_color = TC.BACKGROUND_2
    s.line.fill.background()
    return s


def dot(x, y, d, color, label=None):
    s = plain(slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d)))
    s.fill.solid(); s.fill.fore_color.theme_color = color
    s.line.fill.background()
    if label is not None:
        tf = s.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
        r = p.add_run(); r.text = str(label)
        r.font.size = Pt(16); r.font.bold = True; r.font.color.theme_color = TC.BACKGROUND_1
    return s


def text(x, y, w, h, paras, size=14, anchor=MSO_ANCHOR.TOP, align=PP_ALIGN.LEFT, space_after=0):
    """paras: list of paragraphs; each paragraph is a str or a list of (text, {bold, color, size}) runs."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True; tf.auto_size = MSO_AUTO_SIZE.NONE; tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        for t, o in ([(para, {})] if isinstance(para, str) else para):
            r = p.add_run(); r.text = t
            r.font.size = Pt(o.get("size", size)); r.font.bold = o.get("bold", False)
            r.font.color.theme_color = o.get("color", TC.TEXT_1)
    return tb


# ---------------- content ----------------
title = next(sh for sh in slide.placeholders if sh.placeholder_format.type == 1)
tp = title.text_frame.paragraphs[0]
tr = tp.add_run(); tr.text = TITLE
tr.font.size = Pt(34); tr.font.bold = True; tr.font.color.theme_color = TC.TEXT_2

X = [0.6, 4.7, 8.8]; Y, W, H = 1.6, 3.8, 4.0
heads = [("WEATHER FORECASTING", TC.ACCENT_6), ("EV CHARGING STATIONS", TC.ACCENT_2), ("THIS STUDY", TC.ACCENT_1)]
for i, (tag, col) in enumerate(heads):
    card(X[i], Y, W, H)
    dot(X[i] + 0.3, Y + 0.25, 0.5, col, i + 1)
    text(X[i] + 0.95, Y + 0.25, 2.6, 0.5, [[(tag, {"bold": True, "size": 12, "color": TC.ACCENT_4})]],
         anchor=MSO_ANCHOR.MIDDLE)

# 1 - weather
text(X[0] + 0.3, Y + 0.95, 3.25, 0.75, [[("“Tomorrow = today” is usually right", {"bold": True, "size": 19, "color": TC.TEXT_2})]])
text(X[0] + 0.3, Y + 1.8, 3.25, 2.1, [
    "Weather rarely changes overnight, so a persistence forecast looks highly accurate.",
    "Forecasters report skill instead: the improvement over a reference such as persistence or climatology. "
    "A forecast earns its value on the days the weather changes.",
], size=14, space_after=8)

# 2 - EV stations
text(X[1] + 0.3, Y + 0.85, 3.25, 0.85, [[(f"{100 * stay:.2f}%", {"bold": True, "size": 48, "color": TC.TEXT_2})]])
text(X[1] + 0.3, Y + 1.75, 3.25, 0.6, [[("of available stations are still available 15 minutes later",
                                         {"bold": True, "size": 15})]])
text(X[1] + 0.3, Y + 2.5, 3.25, 1.4, [
    [("Earlier notebook: ", {"bold": True}), (f"copying the current state scored F1 {naive_f1:.4f}; "
                                              f"XGBoost {xgb_f1:.4f}. Near-perfect, and almost no difference.", {})],
], size=14)

# 3 - this study
text(X[2] + 0.3, Y + 0.95, 3.25, 0.75, [[(f"Score only the {100 * base:.2f}% that flip", {"bold": True, "size": 19, "color": TC.TEXT_2})]])
text(X[2] + 0.3, Y + 1.8, 3.25, 1.1, [
    "Target: stations free now that become full",
    "Brier skill = 1 − Brier / Brier of a reference",
], size=14, space_after=6)
rows = [("vs “never flips”", bss_never_xgb), ("vs historical rate (main)", bss_hist_xgb)]
text(X[2] + 0.3, Y + 2.85, 3.25, 0.35, [[("XGBoost skill", {"bold": True, "size": 14, "color": TC.TEXT_2})]])
for j, (lab, v) in enumerate(rows):
    yy = Y + 3.25 + j * 0.36
    text(X[2] + 0.3, yy, 2.4, 0.33, [lab], size=14)
    text(X[2] + 2.6, yy, 0.95, 0.33, [[(f"+{100 * v:.1f}%", {"bold": True, "color": TC.ACCENT_1})]], size=14,
         align=PP_ALIGN.RIGHT)

text(0.6, 5.85, 12.1, 0.8, [[("Takeaway: ", {"bold": True, "color": TC.TEXT_2}),
                             (f"accuracy is dominated by the {100 * stay:.2f}% of no-change cases; skill isolates the "
                              f"{100 * base:.2f}% of flips that actually matter to a driver.", {})]], size=17)

notes = slide.notes_slide
if notes.notes_text_frame is None:
    # the deck's notes master has no body placeholder: reuse the notes text shape of the task slide
    src = prs.slides[titles.index(AFTER_TITLE)].notes_slide
    body = next(sh for sh in src.shapes if sh.is_placeholder and sh.placeholder_format.type == 2)  # BODY
    notes.shapes._spTree.append(copy.deepcopy(body._element))
notes.notes_text_frame.text = (
    "This framing comes from weather forecasting. Predicting that tomorrow will be like today is right most of the time, "
    "so forecasters judge a model by its skill over a reference forecast, and the value lies in the days the weather "
    f"changes. Charging stations behave the same way: {100 * stay:.2f}% of available stations are still available "
    f"15 minutes later. In the earlier notebook, simply copying the current state reached F1 {naive_f1:.4f} against "
    f"XGBoost's {xgb_f1:.4f}, which says nothing about the rare changes. So this study predicts only the flips and "
    "reports Brier skill, using the historical flip rate as the stricter reference.")

# ---------------- order and section: right after the task slide ----------------
ids = prs.slides._sldIdLst
new = ids[-1]
anchor_id = ids[titles.index(AFTER_TITLE)]
ids.remove(new)
anchor_id.addnext(new)
ns14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
for sec_id in prs.part._element.iter(f"{{{ns14}}}sldId"):
    if sec_id.get("id") == anchor_id.get("id"):
        e = copy.deepcopy(sec_id); e.set("id", new.get("id"))
        sec_id.addnext(e)
        break
else:
    raise SystemExit("task slide not found in section list")

prs.save(DECK)
print(f"✅ skill slide inserted after '{AFTER_TITLE}' -> {DECK}")
print(f"   stay-available {100 * stay:.2f}%, flips {100 * base:.2f}%, naive F1 {naive_f1:.4f}, XGB F1 {xgb_f1:.4f}, "
      f"XGB skill vs never-flips {100 * bss_never_xgb:+.1f}%, vs historical {100 * bss_hist_xgb:+.1f}%")
