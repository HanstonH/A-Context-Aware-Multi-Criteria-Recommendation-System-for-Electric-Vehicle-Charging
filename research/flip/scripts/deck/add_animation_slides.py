"""Insert the two SDGNN animation slides (animated GIFs play inside PowerPoint).

    .venv/Scripts/python.exe scripts/deck/add_animation_slides.py [deck.pptx]

Needs results/anim/sdgnn_architecture.gif (scripts/anim/sdgnn_architecture.py, Manim) and
results/anim/sdgnn_in_action.gif + .json (scripts/anim/sdgnn_map.py). Edits the deck in place.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.enum.dml import MSO_THEME_COLOR as TC
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
DECK = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "flip_prediction_results.pptx"
ANIM = ROOT / "results" / "anim"
meta = json.loads((ANIM / "sdgnn_in_action.json").read_text())

SLIDES = [
    dict(after="SDGNN combines a fixed and a learned station graph", title="SDGNN, step by step",
         gif=ANIM / "sdgnn_architecture.gif",
         alt="Animated diagram: input window, A2Unit, static road graph, dynamic attention, gated fusion, GRU, "
             "probability of becoming full",
         notes="Schematic animation of the architecture (no data values). Inputs for the last 4 readings pass "
               "through the A2Unit encoder, then two graph views: messages along fixed road-distance links, and "
               "learned attention that concentrates on about 2-3 of the 8 nearest stations. A gate mixes the two, "
               "twice, a GRU reads the 4 steps, and the hazard head outputs the probability of becoming full."),
    dict(after="Inputs (2/2): context around the station", title="SDGNN on one real evening in Kaohsiung",
         gif=ANIM / "sdgnn_in_action.gif",
         alt="Animated map of Kaohsiung stations showing inputs, road-graph links, learned attention, predicted "
             "risk and the stations that actually became full",
         notes=(f"Real data and the trained model ({meta['run']}). The moment, {meta['moment'][:16]}, was chosen by a "
                f"fixed rule: the test-week {meta['hour']}:00 slot with the most flips in this area. "
                f"{meta['eligible']} stations had a free charger; {meta['flipped']} became full within 15 minutes; "
                f"the model's top {meta['top_k']} risks contained {meta['top_k_hits']} of them, where a random "
                f"top {meta['top_k']} would catch about {meta['random_top_k_expectation']:.2f}. "
                "Attention widths are the model's own last-layer attention at that moment.")),
]

prs = Presentation(DECK)


def title_of(s):
    return next((sh.text_frame.text for sh in s.shapes if sh.is_placeholder and sh.has_text_frame
                 and sh.placeholder_format.type == 1), "")


titles = [title_of(s) for s in prs.slides]
for sd in SLIDES:
    assert sd["title"] not in titles, f"already present: {sd['title']}"
    assert sd["after"] in titles, f"anchor not found: {sd['after']}"
layout = next(l for l in prs.slide_layouts if l.name == "CONTENT")
ns14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide"

for sd in SLIDES:
    slide = prs.slides.add_slide(layout)
    r = next(sh for sh in slide.placeholders if sh.placeholder_format.type == 1).text_frame.paragraphs[0].add_run()
    r.text = sd["title"]; r.font.size = Pt(34); r.font.bold = True; r.font.color.theme_color = TC.TEXT_2
    w_px, h_px = Image.open(sd["gif"]).size
    h = 5.55
    w = h * w_px / h_px
    pic = slide.shapes.add_picture(str(sd["gif"]), Inches((13.333 - w) / 2), Inches(1.32), Inches(w), Inches(h))
    pic._element.nvPicPr.cNvPr.set("descr", sd["alt"])
    notes = slide.notes_slide
    if notes.notes_text_frame is None:
        src = next(s for s in prs.slides if s.has_notes_slide and s.notes_slide.notes_text_frame is not None).notes_slide
        body = next(sh for sh in src.shapes if sh.is_placeholder and sh.placeholder_format.type == 2)
        notes.shapes._spTree.append(copy.deepcopy(body._element))
    notes.notes_text_frame.text = sd["notes"]
    # move after its anchor (and into the anchor's section)
    ids = prs.slides._sldIdLst
    cur = [title_of(s) for s in prs.slides]
    anchor = ids[cur.index(sd["after"])]
    rid = prs.part.relate_to(slide.part, REL)
    e = next(x for x in ids if x.rId == rid)
    ids.remove(e); anchor.addnext(e)
    sec = next((x for x in prs.part._element.iter(f"{{{ns14}}}sldId") if x.get("id") == anchor.get("id")), None)
    if sec is not None:
        ne = copy.deepcopy(sec); ne.set("id", e.get("id")); sec.addnext(ne)

prs.save(DECK)
print("✅ inserted:", [sd["title"] for sd in SLIDES], "->", DECK)
