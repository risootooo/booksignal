# Event study results (kline-proxy study — see README honesty note)

## btcusdt_1m
- window: 2026-11-07 14:56:00+00:00 → 2026-12-07 14:55:00+00:00 (41,751 usable minutes)
- events (5-min move > 3.0x trailing vol, 60-min cooldown): 149 (base rate 0.3569%)
- proxy stress AUC: 0.605 | Spearman vs forward |move|: 0.105
- top-decile hit rate: 0.7663% (lift 2.15x base)
- single-proxy AUCs: vol_z 0.498, range_z 0.647, |flow_imb| 0.441, |mom_5| 0.554
- median score 5 min before events: 17.6 vs 13.1 overall

## ethusdt_1m
- window: 2026-11-07 14:56:00+00:00 → 2026-12-07 14:55:00+00:00 (41,751 usable minutes)
- events (5-min move > 3.0x trailing vol, 60-min cooldown): 143 (base rate 0.3425%)
- proxy stress AUC: 0.606 | Spearman vs forward |move|: 0.132
- top-decile hit rate: 0.6466% (lift 1.89x base)
- single-proxy AUCs: vol_z 0.486, range_z 0.626, |flow_imb| 0.468, |mom_5| 0.534
- median score 5 min before events: 15.8 vs 12.4 overall
