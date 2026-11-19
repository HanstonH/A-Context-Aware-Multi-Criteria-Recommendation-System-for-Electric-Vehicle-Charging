"""Replace slides by title with ONE summary chart slide: historical vs SDGNN vs XGBoost.

    .venv/Scripts/python.exe scripts/deck/replace_with_summary_chart.py [deck.pptx]

Edits the (hand-edited) deck in place; all other slides are untouched. Numbers come from results/final_metrics.csv.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.dml import MSO_THEME_COLOR as TC
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
DECK = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "flip_prediction_results.pptx"
REMOVE = ["Probabilities are calibrated; class weighting breaks them",
          "Attention is learned but barely shifts between peaks",
          "What this means for the recommender"]
TITLE = "XGBoost beats both SDGNN and the historical rate"
SDGNN = "sdgnn_full_poi9"      # the single SDGNN shown: best variant on validation-selected config (full graph, POI-9)

# ---------------- numbers ----------------
m = pd.read_csv(ROOT / "results" / "final_metrics.csv").set_index(["model", "subset"])
models = [("historical", "Historical rate", TC.ACCENT_6), (SDGNN, "SDGNN", TC.ACCENT_1), ("xgb_base", "XGBoost", TC.ACCENT_2)]
rows = [m.loc[(k, "all")] for k, _, _ in models]
base = rows[0].pos_rate                                   # Brier of the "never flips" forecast
skill_never = [100 * (1 - r.brier / base) for r in rows]  # Brier skill vs "never flips" (%)
pr_auc = [r.pr_auc for r in rows]
skill_hist = [100 * r.bss for r in rows]

# ---------------- deck ----------------
prs = Presentation(DECK)


def title_of(s):
    return next((sh.text_frame.text for sh in s.shapes if sh.is_placeholder and sh.has_text_frame
                 and sh.placeholder_format.type == 1), "")


titles = [title_of(s) for s in prs.slides]
assert TITLE not in titles, "summary slide already present"
missing = [t for t in REMOVE if t not in titles]
assert not missing, f"slides not found: {missing}"
pos = min(titles.index(t) for t in REMOVE)                # new slide goes where the first removed one was

# add the new slide BEFORE deleting, so its part name cannot collide with a deleted slide's
layout = next(l for l in prs.slide_layouts if l.name == "CONTENT")
slide = prs.slides.add_slide(layout)
ids = prs.slides._sldIdLst
ns14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
sec_ids = {e.get("id"): e for e in prs.part._element.iter(f"{{{ns14}}}sldId")}
prev_sec = sec_ids.get(ids[pos - 1].get("id"))     # new slide joins the section of the slide before it
removed_ids = []
for t in REMOVE:
    sld = ids[titles.index(t)]
    removed_ids.append(sld)
for sld in removed_ids:
    prs.part.drop_rel(sld.rId)
    ids.remove(sld)



def plain(shape):
    st = shape._element.find(qn("p:style"))
    if st is not None:
        shape._element.remove(st)
    return shape


def text(x, y, w, h, runs, size=14, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True; tf.auto_size = MSO_AUTO_SIZE.NONE; tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]; p.alignment = align
    for t, o in runs:
        r = p.add_run(); r.text = t
        r.font.size = Pt(o.get("size", size)); r.font.bold = o.get("bold", False)
        r.font.color.theme_color = o.get("color", TC.TEXT_1)
    return tb


def bar_chart(x, y, w, h, title, values, fmt, label_fmt):
    cd = CategoryChartData()
    cd.categories = [lab for _, lab, _ in models]
    cd.add_series(title, values, number_format=fmt)
    ch = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), cd).chart
    ch.has_legend = False
    ch.has_title = True
    tf = ch.chart_title.text_frame
    tf.text = title
    f = tf.paragraphs[0].runs[0].font
    f.size = Pt(16); f.bold = True; f.color.theme_color = TC.TEXT_2
    plot = ch.plots[0]
    plot.gap_width = 70
    plot.vary_by_categories = False
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = label_fmt; dl.number_format_is_linked = False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size = Pt(18); dl.font.bold = True; dl.font.color.theme_color = TC.TEXT_1
    for i, (_, _, col) in enumerate(models):
        pt = plot.series[0].points[i]
        pt.format.fill.solid(); pt.format.fill.fore_color.theme_color = col
        pt.format.line.fill.background()
    va = ch.value_axis
    va.minimum_scale = 0; va.maximum_scale = max(values) * 1.25
    va.has_major_gridlines = False; va.visible = False
    ca = ch.category_axis
    ca.tick_labels.font.size = Pt(15); ca.tick_labels.font.color.theme_color = TC.TEXT_1
    ca.format.line.color.theme_color = TC.ACCENT_6
    return ch


# title
tp = next(sh for sh in slide.placeholders if sh.placeholder_format.type == 1).text_frame.paragraphs[0]
r = tp.add_run(); r.text = TITLE
r.font.size = Pt(34); r.font.bold = True; r.font.color.theme_color = TC.TEXT_2

# two charts in cards
for x in (0.6, 6.75):
    c = plain(slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(1.5), Inches(5.95), Inches(4.6)))
    c.adjustments[0] = 0.12 / 4.6
    c.fill.solid(); c.fill.fore_color.theme_color = TC.BACKGROUND_2
    c.line.fill.background()
bar_chart(0.8, 1.65, 5.55, 3.75, "Ranking flips: PR-AUC", pr_auc, "0.000", "0.000")
bar_chart(6.95, 1.65, 5.55, 3.75, "Brier skill vs “never flips” (%)", skill_never, "0.0", "+0.0")
text(0.9, 5.45, 5.35, 0.55, [(f"Higher is better. Random guessing scores the base rate, {base:.4f}.", {"color": TC.ACCENT_4})], size=13)
text(7.05, 5.45, 5.35, 0.55, [(f"Against the historical rate (main reference): SDGNN {skill_hist[1]:+.1f}%, "
                               f"XGBoost {skill_hist[2]:+.1f}%.", {"color": TC.ACCENT_4})], size=13)
text(0.6, 6.3, 12.1, 0.55, [("Takeaway: ", {"bold": True, "color": TC.TEXT_2}),
                            ("the graph network improves on the historical rate, but a tuned XGBoost on recent "
                             "occupancy does better on both ranking and probability skill.", {})], size=16)

slide.notes_slide  # create notes page
notes = slide.notes_slide
if notes.notes_text_frame is None:
    src = next(s for s in prs.slides if s.has_notes_slide and s.notes_slide.notes_text_frame is not None).notes_slide
    body = next(sh for sh in src.shapes if sh.is_placeholder and sh.placeholder_format.type == 2)
    notes.shapes._spTree.append(copy.deepcopy(body._element))
notes.notes_text_frame.text = (
    f"Three models side by side on the test week. Left: PR-AUC, how well each ranks the rare flips "
    f"({pr_auc[0]:.3f}, {pr_auc[1]:.3f}, {pr_auc[2]:.3f}). Right: Brier skill against always predicting no flip "
    f"({skill_never[0]:+.1f}%, {skill_never[1]:+.1f}%, {skill_never[2]:+.1f}%). The SDGNN shown is the best variant, "
    "the full graph model with the 9-category POI scheme.")

# move to position and section
new = next(e for e in ids if e.rId == prs.part.relate_to(slide.part, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide"))
ids.remove(new)
ids.insert(pos, new)
ne = copy.deepcopy(prev_sec); ne.set("id", new.get("id")); prev_sec.addnext(ne)
for e in removed_ids:
    s = sec_ids.get(e.get("id"))
    if s is not None:
        s.getparent().remove(s)

prs.save(DECK)
print(f"✅ removed {len(REMOVE)} slides; inserted '{TITLE}' at slide {pos + 1} -> {DECK}")
print("   PR-AUC", [round(v, 4) for v in pr_auc], "skill vs never-flips %", [round(v, 2) for v in skill_never])
