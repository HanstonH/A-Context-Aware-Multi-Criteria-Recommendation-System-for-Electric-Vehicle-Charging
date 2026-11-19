"""Manim explainer of the SDGNN architecture (schematic; no data values are shown).

Deck GIF (results/anim/sdgnn_architecture.gif): render the MP4 below (--format mp4), copy it to
results/anim/sdgnn_architecture.mp4, then build a 64-colour GIF that opens with the final frame for 1.5 s
(so PowerPoint thumbnails, print and PDF show the whole diagram) followed by the animation, using the
imageio-ffmpeg binary: inputs [last frame looped 1.5 s] + [mp4] -> concat -> palettegen/paletteuse.

Render (from research/flip):
  .venv/Scripts/python.exe -m manim -qm -r 1280,720 --frame_rate 15 --format gif \
      scripts/anim/sdgnn_architecture.py SDGNNExplainer
"""
from manim import (BOLD, DOWN, LEFT, RIGHT, UP, WHITE, AnimationGroup, Arrow, Create, CurvedArrow, Dot, FadeIn,
                   FadeOut, GrowArrow, LaggedStart, Line, MoveAlongPath, Rectangle, RoundedRectangle, Scene, Square,
                   SurroundingRectangle, Text, ValueTracker, VGroup, always_redraw, config, linear, np, smooth)

config.background_color = WHITE
FONT = "Calibri"
DK, SLATE, TEAL, AMBER, RED, GREY, LT = "#0E3B43", "#5B7C85", "#14A38B", "#F2A93B", "#D64545", "#A9B6BA", "#EDF4F3"
# 7 schematic stations: a centre station and 6 neighbours
NODES = np.array([[0, 0], [0.8, 0.25], [0.45, -0.62], [-0.4, -0.7], [-0.85, 0.05], [-0.45, 0.62], [0.4, 0.68]])


def T(s, size=0.45, color=DK, bold=False):
    return Text(s, font=FONT, color=color, weight=BOLD if bold else "NORMAL").scale(size)


def box(w, h, label, color=LT, stroke=SLATE, label_color=DK):
    r = RoundedRectangle(corner_radius=0.15, width=w, height=h, fill_color=color, fill_opacity=1,
                         stroke_color=stroke, stroke_width=2)
    t = T(label, 0.42, label_color, bold=True).next_to(r.get_top(), DOWN, buff=0.12)
    return VGroup(r, t)


def mini_graph(center, colors, scale=1.0, r=0.09):
    pts = [np.array([*(center[:2] + scale * p), 0]) for p in NODES]
    dots = VGroup(*[Dot(p, radius=r * (1.35 if i == 0 else 1), color=c) for i, (p, c) in enumerate(zip(pts, colors))])
    return pts, dots


class SDGNNExplainer(Scene):
    def caption(self, old, s):
        new = T(s, 0.5, SLATE).to_edge(DOWN, buff=0.35)
        if old is None:
            self.play(FadeIn(new, shift=UP * 0.1), run_time=0.6)
        else:
            self.play(FadeOut(old, shift=UP * 0.1), FadeIn(new, shift=UP * 0.1), run_time=0.6)
        return new

    def construct(self):
        title = T("How SDGNN predicts a flip", 0.85, DK, bold=True).to_edge(UP, buff=0.35)
        self.play(FadeIn(title, shift=DOWN * 0.2), run_time=0.8)

        # ---- 1. input window: 4 time slices of the station network ----
        cap = self.caption(None, "1 · Input: every station's last 4 readings (21 features each)")
        seq = [[TEAL, TEAL, TEAL, AMBER, TEAL, TEAL, TEAL], [AMBER, TEAL, AMBER, AMBER, TEAL, TEAL, TEAL],
               [AMBER, TEAL, AMBER, RED, TEAL, AMBER, TEAL], [RED, AMBER, AMBER, RED, TEAL, AMBER, TEAL]]
        slices = VGroup()
        for k, (lab, cols) in enumerate(zip(["t−45", "t−30", "t−15", "t"], seq)):
            c = np.array([-3.2 + 0.32 * k, 0.55 - 0.32 * k, 0])
            r = RoundedRectangle(corner_radius=0.12, width=2.6, height=1.9, fill_color=LT, fill_opacity=0.95,
                                 stroke_color=SLATE, stroke_width=2).move_to(c)
            _, dots = mini_graph(c, cols, 0.95)
            lab_t = T(lab, 0.38, SLATE, bold=True).next_to(r.get_corner(UP + LEFT), DOWN + RIGHT, buff=0.1)
            g = VGroup(r, dots, lab_t)
            slices.add(g)
            self.play(FadeIn(g, shift=RIGHT * 0.15), run_time=0.55)
        legend = VGroup(*[VGroup(Dot(radius=0.08, color=c), T(t, 0.36, DK)).arrange(RIGHT, buff=0.12)
                          for c, t in [(TEAL, "free chargers"), (AMBER, "filling up"), (RED, "full")]]
                        ).arrange(RIGHT, buff=0.45).next_to(slices, RIGHT, buff=0.7)
        self.play(FadeIn(legend), run_time=0.5)
        self.wait(1.2)

        # ---- 2. A2Unit encoder ----
        self.play(FadeOut(legend), slices.animate.scale(0.5).move_to([-6.15, 0, 0]), run_time=0.9)
        a2 = box(1.7, 1.2, "A2Unit").move_to([-3.45, 0, 0])
        a2_sub = T("per-station\nencoder", 0.34, SLATE).move_to(a2[0].get_center() + DOWN * 0.18)
        ar1 = Arrow(slices.get_right(), a2.get_left(), buff=0.12, color=GREY, stroke_width=5)
        cap = self.caption(cap, "2 · A2Unit turns each station's features into a hidden vector")
        self.play(GrowArrow(ar1), FadeIn(a2), FadeIn(a2_sub), run_time=0.8)
        self.flow(ar1, TEAL)

        # ---- 3. static and dynamic graph branches ----
        st_box = box(3.3, 2.15, "Static graph").move_to([-0.6, 1.2, 0])
        dy_box = box(3.3, 2.15, "Dynamic graph").move_to([-0.6, -1.3, 0])
        ar_s = Arrow(a2.get_right(), st_box.get_left(), buff=0.1, color=GREY, stroke_width=5)
        ar_d = Arrow(a2.get_right(), dy_box.get_left(), buff=0.1, color=GREY, stroke_width=5)
        cap = self.caption(cap, "3a · Static: messages flow along fixed road-distance links")
        self.play(GrowArrow(ar_s), GrowArrow(ar_d), FadeIn(st_box), FadeIn(dy_box), run_time=0.8)
        s_c = st_box[0].get_center() + DOWN * 0.15
        s_pts, s_dots = mini_graph(s_c, [DK] + [SLATE] * 6, 0.85, 0.08)
        widths = [5, 4, 3, 2.5, 1.8, 1.2]                        # closer by road -> stronger fixed link
        s_edges = VGroup(*[Line(s_pts[i + 1], s_pts[0], stroke_width=w, color=TEAL, stroke_opacity=0.8)
                           for i, w in enumerate(widths)])
        self.play(Create(s_edges), FadeIn(s_dots), run_time=0.8)
        msgs = [Dot(radius=0.06, color=AMBER) for _ in range(6)]
        self.play(LaggedStart(*[MoveAlongPath(m, Line(s_pts[i + 1], s_pts[0]), rate_func=smooth)
                                for i, m in enumerate(msgs)], lag_ratio=0.12), run_time=1.4)
        self.remove(*msgs)

        cap = self.caption(cap, "3b · Dynamic: learned attention picks which neighbours matter (about 2–3 of 8)")
        d_c = dy_box[0].get_center() + DOWN * 0.15
        d_pts, d_dots = mini_graph(d_c, [DK] + [SLATE] * 6, 0.85, 0.08)
        focus = ValueTracker(0.0)                                  # 0 = uniform, 1 = learned focus
        target = np.array([0.36, 0.05, 0.27, 0.06, 0.20, 0.06])    # schematic: weight on ~3 neighbours
        def d_edges():
            w = (1 - focus.get_value()) * np.full(6, 1 / 6) + focus.get_value() * target
            return VGroup(*[Line(d_pts[i + 1], d_pts[0], stroke_width=1 + 22 * w[i], color=AMBER,
                                 stroke_opacity=0.35 + 1.6 * w[i]) for i in range(6)])
        dyn = always_redraw(d_edges)
        self.play(FadeIn(dyn), FadeIn(d_dots), run_time=0.6)
        self.play(focus.animate.set_value(1.0), run_time=1.6)
        self.wait(0.6)

        # ---- 4. gated fusion, x2 layers ----
        gate = box(2.0, 2.3, "Gated fusion").move_to([2.45, 0, 0])
        ar_g1 = Arrow(st_box.get_right(), gate.get_left() + UP * 0.4, buff=0.1, color=GREY, stroke_width=5)
        ar_g2 = Arrow(dy_box.get_right(), gate.get_left() + DOWN * 0.4, buff=0.1, color=GREY, stroke_width=5)
        cap = self.caption(cap, "4 · A learned gate mixes both views per station:  h + g·static + (1−g)·dynamic")
        self.play(GrowArrow(ar_g1), GrowArrow(ar_g2), FadeIn(gate), run_time=0.8)
        g = ValueTracker(0.5)
        base = gate[0].get_center() + DOWN * 0.15
        def bars():
            gv = g.get_value()
            b1 = Rectangle(width=1.4 * gv, height=0.28, fill_color=TEAL, fill_opacity=1, stroke_width=0)
            b2 = Rectangle(width=1.4 * (1 - gv), height=0.28, fill_color=AMBER, fill_opacity=1, stroke_width=0)
            b1.move_to(base + UP * 0.25, aligned_edge=LEFT).shift(LEFT * 0.7)
            b2.move_to(base + DOWN * 0.25, aligned_edge=LEFT).shift(LEFT * 0.7)
            return VGroup(b1, b2)
        bar = always_redraw(bars)
        lab = VGroup(T("g", 0.36, DK, True).move_to(base + UP * 0.62 + LEFT * 0.55),
                     T("1−g", 0.36, DK, True).move_to(base + DOWN * 0.62 + LEFT * 0.45))
        self.play(FadeIn(bar), FadeIn(lab), run_time=0.5)
        self.play(g.animate.set_value(0.66), run_time=0.8)
        self.play(g.animate.set_value(0.38), run_time=0.8)
        loop = CurvedArrow(gate.get_top() + LEFT * 0.3, st_box.get_top() + RIGHT * 0.9, angle=1.2, color=SLATE,
                           stroke_width=3)
        loop_t = T("× 2 layers", 0.4, SLATE, True).next_to(loop, UP, buff=0.05)
        self.play(Create(loop), FadeIn(loop_t), run_time=0.8)
        self.wait(0.5)

        # ---- 5. GRU over time ----
        gru = box(2.0, 1.25, "GRU over time").move_to([5.15, 0.6, 0])
        ar_r = Arrow(gate.get_right(), gru.get_left(), buff=0.1, color=GREY, stroke_width=5)
        cells = VGroup(*[Square(0.3, fill_color=WHITE, fill_opacity=1, stroke_color=SLATE, stroke_width=2)
                         for _ in range(4)]).arrange(RIGHT, buff=0.14).move_to(gru[0].get_center() + DOWN * 0.18)
        cap = self.caption(cap, "5 · A GRU reads the 4 time steps in order")
        self.play(GrowArrow(ar_r), FadeIn(gru), FadeIn(cells), run_time=0.8)
        hl = SurroundingRectangle(cells[0], color=TEAL, buff=0.05, stroke_width=4)
        self.play(Create(hl), run_time=0.3)
        for k in range(1, 4):
            self.play(hl.animate.move_to(cells[k]), cells[k - 1].animate.set_fill(TEAL, 0.6), run_time=0.35,
                      rate_func=linear)
        self.play(cells[3].animate.set_fill(TEAL, 0.6), FadeOut(hl), run_time=0.3)

        # ---- 6. hazard head -> probability ----
        out = box(2.0, 1.25, "P(full in 15 min)", color=WHITE, stroke=DK).move_to([5.15, -1.55, 0])
        ar_o = Arrow(gru.get_bottom(), out.get_top(), buff=0.08, color=GREY, stroke_width=5)
        frame = Rectangle(width=1.5, height=0.3, stroke_color=DK, stroke_width=2).move_to(out[0].get_center() + DOWN * 0.18)
        p = ValueTracker(0.0)
        fill = always_redraw(lambda: Rectangle(width=max(1e-3, 1.5 * p.get_value()), height=0.3, stroke_width=0,
                                               fill_color=RED, fill_opacity=1).move_to(frame.get_left(), aligned_edge=LEFT))
        cap = self.caption(cap, "6 · The hazard head outputs a calibrated probability of becoming full")
        self.play(GrowArrow(ar_o), FadeIn(out), FadeIn(frame), run_time=0.7)
        self.add(fill)
        self.play(p.animate.set_value(0.62), run_time=1.2)
        self.wait(2.5)

    def flow(self, arrow, color, n=3):
        path = Line(arrow.get_start(), arrow.get_end())
        dots = [Dot(radius=0.07, color=color) for _ in range(n)]
        self.play(LaggedStart(*[MoveAlongPath(d, path, rate_func=smooth) for d in dots], lag_ratio=0.3), run_time=1.0)
        self.remove(*dots)
