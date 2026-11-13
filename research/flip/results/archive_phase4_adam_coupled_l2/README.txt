Archived: first Phase-4 pass used torch.optim.Adam with coupled L2 weight decay, which drove the
attention q/k weights to exactly 0 (uniform attention). Superseded by the AdamW rerun. Kept for transparency;
not used in REPORT.md.
