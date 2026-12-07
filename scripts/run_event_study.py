"""Run the historical event study on data/*.csv and write results/.

Usage: python scripts/run_event_study.py
Outputs results/event_study.json and results/event_study.md.
"""

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from booksignal.events import build_frame, evaluate  # noqa: E402

results = {}
for path in sorted((ROOT / "data").glob("*_1m.csv")):
    df = pd.read_csv(path)
    frame = build_frame(df)
    res = evaluate(frame)
    res["window_start"] = str(frame["datetime"].iloc[0]) if "datetime" in frame else str(df["open_time"].iloc[0])
    res["window_end"] = str(frame["datetime"].iloc[-1]) if "datetime" in frame else str(df["open_time"].iloc[-1])
    results[path.stem] = res
    print(path.stem, json.dumps(res, indent=1, default=str))

(ROOT / "results" / "event_study.json").write_text(json.dumps(results, indent=1, default=str))
lines = ["# Event study results (kline-proxy study — see README honesty note)", ""]
for name, r in results.items():
    lines += [
        f"## {name}",
        f"- window: {r['window_start']} → {r['window_end']} ({r['n_minutes']:,} usable minutes)",
        f"- events (5-min move > {r['event_k']}x trailing vol, 60-min cooldown): {r['n_events']} "
        f"(base rate {r['base_rate']:.4%})",
        f"- proxy stress AUC: {r['auc_proxy_stress']:.3f} | Spearman vs forward |move|: "
        f"{r['spearman_score_fwdabs']:.3f}",
        f"- top-decile hit rate: {r['top_decile_hit_rate']:.4%} (lift {r['lift_vs_base']:.2f}x base)",
        f"- single-proxy AUCs: vol_z {r['auc_vol_z']:.3f}, range_z {r['auc_range_z']:.3f}, "
        f"|flow_imb| {r['auc_flow_imb']:.3f}, |mom_5| {r['auc_mom_5']:.3f}",
        f"- median score 5 min before events: {r.get('median_pre_event_score', float('nan')):.1f} "
        f"vs {r.get('median_score_all', float('nan')):.1f} overall",
        "",
    ]
(ROOT / "results" / "event_study.md").write_text("\n".join(lines))
print("wrote results/event_study.json and results/event_study.md")
