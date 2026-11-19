"""Real-data animation: the trained SDGNN on one test-week evening in Kaohsiung.

  .venv/Scripts/python.exe scripts/anim/sdgnn_map.py

Everything shown comes from saved data and the trained checkpoint:
  inputs  = grid.npz free/total for the 4-step lookback window
  static  = road-distance Gaussian kernel W (graph.npz)
  dynamic = the model's own last-layer attention at that moment (re-run from the best checkpoint)
  output  = P(full within 15 min) from the model (asserted equal to results/preds/<run>.parquet)
  truth   = labels.parquet flip_15 at that moment
The moment is chosen by a fixed rule: the test-week slot at the evening peak hour (from attention_stats.json)
with the most actual flips inside the map area; ties -> earliest.
Writes results/anim/sdgnn_in_action.{mp4,gif,png} and sdgnn_in_action.json (what was shown).
"""
from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from pathlib import Path

import imageio_ffmpeg
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from matplotlib.animation import FFMpegWriter, FuncAnimation
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, LogNorm

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src import train_sdgnn as T                                   # noqa: E402
from src.config import data_dir, horizon_steps, load_config, results_dir, seed_everything  # noqa: E402
from src.sdgnn import SDGNN, flip_prob, normalized_adjacency       # noqa: E402
from src.sdgnn_data import split_times, windows                    # noqa: E402

RUN = "sdgnn_full_poi9"
DK, SLATE, TEAL, AMBER, RED, GREY, LT = "#0E3B43", "#5B7C85", "#14A38B", "#F2A93B", "#D64545", "#A9B6BA", "#EDF4F3"
FPS = 12
plt.rcParams.update({"font.family": "Arial", "font.size": 13})   # Calibri renders incompletely in this matplotlib

cfg = load_config()
seed_everything(cfg["seed"])
R, D = results_dir(cfg), data_dir(cfg)
OUT = R / "anim"
OUT.mkdir(exist_ok=True)
H = list(horizon_steps(cfg))[0]
STEPS = horizon_steps(cfg)[H]

# ---------------- model + bundle ----------------
info = json.loads((R / "sdgnn_runs" / f"{RUN}.json").read_text())
args = T.parser().parse_args(["--run", RUN])
for k, v in info["args"].items():
    setattr(args, k, v)
args.cfg = cfg
dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
b = T.get_bundle(cfg, args.poi, not args.no_weather)
K = max(horizon_steps(cfg).values())
model = SDGNN(b.X.shape[-1], b.static.shape[-1], b.n_poi, args.hidden, args.layers, K, args.variant, args.dropout).to(dev)
ck = torch.load(R / "checkpoints" / RUN / f"epoch_{info['best_epoch']:03d}.pt", weights_only=False, map_location=dev)
model.load_state_dict(ck["model"])
model.eval()
A = normalized_adjacency(torch.from_numpy(b.W)).to(dev)
nbr = torch.from_numpy(b.nbr_order[:, :args.topk]).long().to(dev)

# ---------------- area and moment ----------------
st = b.st.reset_index(drop=True)
att_stats = json.loads((R / "attention_stats.json").read_text(encoding="utf-8"))
city, hour = att_stats["city"], att_stats["evening_hour"]
busy = pd.read_parquet(D / "station_busy.parquet").busy.values
core = (st.city == city).values & busy
lo_lat, hi_lat = np.quantile(st.lat[core], [0.12, 0.88])
c_lon = float(np.median(st.lon[core]))
lat_span = (hi_lat - lo_lat) + 0.01
lon_span = lat_span * (0.62 * 12.8) / (0.86 * 7.2) / np.cos(np.radians((lo_lat + hi_lat) / 2))
bbox = (c_lon - lon_span / 2, c_lon + lon_span / 2, lo_lat - 0.005, hi_lat + 0.005)
inside = ((st.lon >= bbox[0]) & (st.lon <= bbox[1]) & (st.lat >= bbox[2]) & (st.lat <= bbox[3])).values
region = np.where(inside)[0]

lab = pd.read_parquet(D / "labels.parquet")
test = lab[lab.split == "test"]
tt = split_times(b, "test", args.lookback)
cand = tt[(b.gi[tt].hour == hour) & (b.gi[tt].minute == 0)]
tr = test[test.t_idx.isin(cand) & test.n_idx.isin(region)]
flips_per_t = tr.groupby("t_idx")[f"flip_{H}"].sum().reindex(cand, fill_value=0)
t_star = int(flips_per_t.index[np.argmax(flips_per_t.values)])
when = b.gi[t_star]
rows = test[(test.t_idx == t_star) & test.n_idx.isin(region)]
elig = rows.n_idx.values                                   # stations with >=1 free charger (valid labels)
flipped = rows.n_idx.values[rows[f"flip_{H}"].values == 1]

# ---------------- run the model at that moment ----------------
with torch.no_grad():
    x = b.X[windows(np.array([t_star]), args.lookback)].to(dev)
    lg = model(x, b.static.to(dev), b.poi.to(dev), A, nbr, keep_attn=True).cpu()
    att = model.layers[-1].last_attn.reshape(1, args.lookback, *model.layers[-1].last_attn.shape[1:])[0, -1].cpu().numpy()
p_all = flip_prob(lg, STEPS, 1.0)[0].numpy()   # same as results/preds/<run>.parquet (no temperature scaling)
saved = pd.read_parquet(R / "preds" / f"{RUN}.parquet")
saved = saved[(saved.split == "test") & (saved.t_idx == t_star)].set_index("n_idx")[f"p_{H}"]
chk = saved.reindex(elig).values
assert np.allclose(chk, p_all[elig], atol=1e-5), "re-run predictions differ from saved test predictions"

# ---------------- inputs (4-step window) ----------------
G = np.load(D / "grid.npz", allow_pickle=True)
win_t = [t_star - args.lookback + 1 + k for k in range(args.lookback)]
with np.errstate(all="ignore"):
    fr = np.where(G["obs"][win_t], G["free"][win_t] / np.maximum(G["total"][win_t], 1), np.nan)[:, region]
total = np.nan_to_num(G["total"][t_star][region], nan=1)

# ---------------- geometry ----------------
xy = np.c_[st.lon.values, st.lat.values]
rxy = xy[region]
pos_in_region = {n: i for i, n in enumerate(region)}
rg = np.load(D / "osm" / "road_graph.npz")
m = (rg["lon"] >= bbox[0]) & (rg["lon"] <= bbox[1]) & (rg["lat"] >= bbox[2]) & (rg["lat"] <= bbox[3])
seg = m[rg["u"]] & m[rg["v"]]
roads = np.stack([np.c_[rg["lon"][rg["u"][seg]], rg["lat"][rg["u"][seg]]],
                  np.c_[rg["lon"][rg["v"][seg]], rg["lat"][rg["v"][seg]]]], axis=1)
W = b.W
sub = W[np.ix_(region, region)]
ii, jj = np.where(np.triu(sub, 1) > 0.01)        # every road-kernel link (cutoff ~1.3 km)
s_seg = np.stack([rxy[ii], rxy[jj]], axis=1)
s_w = sub[ii, jj]
a_seg, a_w = [], []
for n in elig:
    for r in range(args.topk):
        j = int(b.nbr_order[n, r])
        a_seg.append([xy[j], xy[n]]); a_w.append(att[n, r])
a_seg, a_w = np.array(a_seg), np.array(a_w)
elig_r = np.array([pos_in_region[n] for n in elig])
flip_r = np.array([pos_in_region[n] for n in flipped], dtype=int)
p_el = p_all[elig]
order = np.argsort(-p_el)
mx, my = 0.06 * (bbox[1] - bbox[0]), 0.06 * (bbox[3] - bbox[2])
away = lambda r_: bbox[0] + mx < rxy[r_, 0] < bbox[1] - mx and bbox[2] + my < rxy[r_, 1] < bbox[3] - my
lab_order = [j for j in order if away(elig_r[j])][:5]          # label only stations away from the map edge
top_k = 10
top_hits = int(np.isin(elig[order[:top_k]], flipped).sum())
base_rate = test[f"flip_{H}"].mean()

# ---------------- figure ----------------
fig = plt.figure(figsize=(12.8, 7.2), dpi=100, facecolor="white")
ax = fig.add_axes([0.02, 0.04, 0.62, 0.86])
ax.set_xlim(bbox[0], bbox[1]); ax.set_ylim(bbox[2], bbox[3])
ax.set_aspect(1 / np.cos(np.radians(np.mean(bbox[2:]))))
ax.set_xticks([]); ax.set_yticks([])
for s in ax.spines.values():
    s.set_color(GREY)
ax.add_collection(LineCollection(roads, colors="#D9E1E3", linewidths=0.35, zorder=0))
fig.text(0.02, 0.93, f"SDGNN on real data · {city}, busiest area · {when:%a %d %b %Y, %H:%M}", fontsize=19,
         fontweight="bold", color=DK)
panel = fig.add_axes([0.665, 0.04, 0.32, 0.86]); panel.axis("off")
panel.set_xlim(0, 1); panel.set_ylim(0, 1); panel.set_autoscale_on(False)
PT = dict(transform=panel.transAxes)
t_stage = panel.text(0, 0.98, "", fontsize=20, fontweight="bold", color=DK, va="top", **PT)
t_body = panel.text(0, 0.88, "", fontsize=14, color="#1C2427", va="top", linespacing=1.35, **PT)
t_clock = panel.text(0, 0.55, "", fontsize=30, fontweight="bold", color=SLATE, va="top", **PT)
t_stats = panel.text(0, 0.55, "", fontsize=14, color="#1C2427", va="top", linespacing=1.5, **PT)
t_src = fig.text(0.02, 0.012, f"Model: {RUN} (best epoch {info['best_epoch']}). Moment chosen by rule: test-week "
                 f"{hour:02d}:00 slot with the most flips in this area.", fontsize=10, color=SLATE)

free_cmap = LinearSegmentedColormap.from_list("free", [RED, AMBER, TEAL])
p_cmap = LinearSegmentedColormap.from_list("p", ["#9FDCCD", AMBER, RED])
p_norm = LogNorm(vmin=1e-3, vmax=0.1)
size = 18 + 10 * np.sqrt(total)
bg = ax.scatter(rxy[:, 0], rxy[:, 1], s=size, c=GREY, edgecolors="white", linewidths=0.4, zorder=3)
s_lines = LineCollection(s_seg, colors=DK, linewidths=1.0 + 3 * s_w, alpha=0.0, zorder=3.5)
ax.add_collection(s_lines)
a_lines = LineCollection(a_seg, colors=AMBER, linewidths=0, alpha=0.9, zorder=2)
ax.add_collection(a_lines)
pulses = ax.scatter([], [], s=22, c=AMBER, edgecolors=DK, linewidths=0.4, zorder=4)
rings = ax.scatter([], [], s=[], facecolors="none", edgecolors=RED, linewidths=2.5, zorder=5)
labels = [ax.text(0, 0, "", fontsize=12, fontweight="bold", color=DK, zorder=6, clip_on=True,
                  bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=GREY, lw=0.6, alpha=0.9)) for _ in range(5)]
rank = {int(n): int(np.where(elig[order] == n)[0][0]) + 1 for n in flipped}
flip_lbl = [ax.text(0, 0, "", fontsize=12, fontweight="bold", color=RED, zorder=7, clip_on=True,
                    bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=RED, lw=1.0, alpha=0.95)) for _ in flipped]
cax = fig.add_axes([0.668, 0.16, 0.29, 0.025]); cax.set_visible(False)
cb = fig.colorbar(plt.cm.ScalarMappable(norm=p_norm, cmap=p_cmap), cax=cax, orientation="horizontal")
cb.set_label("P(full within 15 min), log scale", fontsize=12, color=SLATE)
cb.outline.set_edgecolor(GREY)
key = [panel.scatter([0.02], [y], s=90, c=c, transform=panel.transAxes, clip_on=False) for y, c in
       ((0.27, TEAL), (0.22, AMBER), (0.17, RED))]
key_t = [panel.text(0.07, y, t, fontsize=13, va="center", color="#1C2427", **PT) for y, t in
         ((0.27, "many chargers free"), (0.22, "few free"), (0.17, "full"))]

STAGES = [  # name, frames
    ("input", 4 * 14), ("static", 40), ("dynamic", 40), ("predict", 36), ("truth", 30), ("hold", 30)]
starts = np.cumsum([0] + [n for _, n in STAGES])
TOTAL = int(starts[-1])
rng = np.random.default_rng(0)
pick = rng.choice(len(s_seg), size=min(220, len(s_seg)), replace=False)
off = rng.random(len(pick))


def body(s):
    return "\n".join(textwrap.wrap(s, 34))


def set_key(visible):
    for a in key + key_t:
        a.set_visible(visible)


def update(f):
    stage = next(i for i in range(len(STAGES)) if f < starts[i + 1])
    name, n = STAGES[stage]
    u = (f - starts[stage]) / max(n - 1, 1)
    pulses.set_offsets(np.empty((0, 2)))
    if name == "input":
        k = min(int(u * args.lookback), args.lookback - 1)
        mins = 15 * (args.lookback - 1 - k)
        t_stage.set_text("1 · Input window")
        t_body.set_text(body("Every station's last hour of readings: free chargers, charging, faults, time since "
                             "change, calendar, weather and POI. Colour = share of chargers free."))
        t_clock.set_text(f"{(when - pd.Timedelta(minutes=mins)):%H:%M}" + ("  (t)" if mins == 0 else f"  (t−{mins})"))
        t_stats.set_text("")
        v = fr[k]
        bg.set_facecolor(np.where(np.isfinite(v)[:, None], free_cmap(np.nan_to_num(v)), matplotlib.colors.to_rgba(GREY)))
        set_key(True)
    elif name == "static":
        t_stage.set_text("2 · Static road graph")
        t_body.set_text(body("Information flows between stations along fixed links weighted by road distance "
                             "(Gaussian kernel, about 1.3 km cutoff)."))
        t_clock.set_text(""); set_key(False)
        s_lines.set_alpha(min(1, 2 * u) * 0.8)
        bg.set_alpha(1 - 0.6 * min(1, 2 * u))
        ph = (u * 2.5 + off) % 1.0
        a, c = s_seg[pick, 0], s_seg[pick, 1]
        pulses.set_offsets(a + (c - a) * ph[:, None])
    elif name == "dynamic":
        t_stage.set_text("3 · Learned attention")
        t_body.set_text(body(f"For each station with a free charger, the model weighs its {args.topk} nearest "
                             "stations. Thickness = the model's actual attention at this moment."))
        s_lines.set_alpha(0.8 * (1 - u) + 0.08 * u)
        bg.set_alpha(0.4 + 0.6 * min(1, 2 * u))
        a_lines.set_linewidths(0.2 + 7 * a_w * min(1, 1.5 * u))
        a_lines.set_alpha(0.85)
    elif name == "predict":
        t_stage.set_text("4 · Predicted risk")
        t_body.set_text(body("Gated fusion and a GRU over the 4 steps give each station a probability of becoming "
                             "full within 15 minutes. Already-full stations are grey."))
        a_lines.set_alpha(0.85 * (1 - u) + 0.25 * u)
        col = np.tile(matplotlib.colors.to_rgba(GREY), (len(region), 1))
        pc = p_cmap(p_norm(np.clip(p_el, 1e-3, 0.1)))
        col[elig_r] = (1 - u) * col[elig_r] + u * pc
        bg.set_facecolor(col)
        cax.set_visible(u > 0.15)
        for j, lab_ in enumerate(labels):
            if u > 0.5:
                n = elig_r[lab_order[j]]
                lab_.set_position((rxy[n, 0] + 0.002, rxy[n, 1] + 0.002)); lab_.set_text(f"{p_el[lab_order[j]]:.2f}")
            else:
                lab_.set_text("")
    else:  # truth / hold
        t_stage.set_text("5 · What actually happened")
        t_body.set_text(body(f"Red rings: stations that really became full by {(when + pd.Timedelta(minutes=H)):%H:%M}."))
        pulse = 1 + 0.35 * np.sin(2 * np.pi * (f - starts[4]) / 18)
        if len(flip_r):
            rings.set_offsets(rxy[flip_r]); rings.set_sizes((size[flip_r] * 3.2 * pulse))
        for lab_ in labels:
            lab_.set_text("")
        for j, (n, fl) in enumerate(zip(flipped, flip_lbl)):
            r_ = pos_in_region[n]
            fl.set_position((rxy[r_, 0] + 0.003, rxy[r_, 1] + (0.003 if j % 2 == 0 else -0.006)))
            fl.set_text(f"P = {p_all[n]:.2f} · rank {rank[int(n)]} of {len(elig)}")
        t_stats.set_text(f"Stations with a free charger: {len(elig)}\n"
                         f"Became full within {H} min: {len(flipped)}\n"
                         f"Of the model's top {top_k} risks: {top_hits} did\n"
                         f"(a random top {top_k} would catch ~{top_k * len(flipped) / max(len(elig), 1):.1f})")
    return []


anim = FuncAnimation(fig, update, frames=TOTAL, interval=1000 / FPS, blit=False)
plt.rcParams["animation.ffmpeg_path"] = imageio_ffmpeg.get_ffmpeg_exe()
mp4 = OUT / "sdgnn_in_action.mp4"
anim.save(mp4, writer=FFMpegWriter(fps=FPS, bitrate=2500))
update(TOTAL - 1); fig.savefig(OUT / "sdgnn_in_action.png", dpi=100)
gif = OUT / "sdgnn_in_action.gif"
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-y", "-i", str(mp4), "-vf",
                f"fps={FPS},split[s0][s1];[s0]palettegen=max_colors=96:stats_mode=diff[p];"
                "[s1][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", "-loop", "0", str(gif)], check=True)
meta = dict(run=RUN, moment=str(when), city=city, hour=hour, area_bbox=bbox, stations_in_area=int(len(region)),
            eligible=int(len(elig)), flipped=int(len(flipped)), top_k=top_k, top_k_hits=top_hits,
            random_top_k_expectation=top_k * len(flipped) / max(len(elig), 1), test_base_rate=float(base_rate),
            static_edges=int(len(s_seg)), attention_edges=int(len(a_seg)),
            preds_match_saved=True, candidates=int(len(cand)), flips_per_candidate=flips_per_t.astype(int).tolist())
(OUT / "sdgnn_in_action.json").write_text(json.dumps(meta, indent=2, default=str))
print("✅ wrote", mp4.name, gif.name, "| moment", when, "| flips", len(flipped), "of", len(elig),
      f"| top-{top_k} hits {top_hits}")
