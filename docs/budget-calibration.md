# Budget calibration log — erelong

One row per lead session that ran workers, written before its handoff (budget block in
`docs/bbq/2026-11-30-m1.md`). K starts at 0.79M tokens per point; the aim is to learn the real K.

| date | session | meter reading start / end | lead context (est.) | workers' tokens | ledger points (tokens ÷ K × 1.5) | landed |
|---|---|---|---|---|---|---|
| 2026-11-30 | M1 stage 1, lead Sonnet 5.5 high | not read: this terminal has no usage tool; Chris Wells to give the weekly meter's start and end | about 250k (an estimate, not a count) | 616,411 (builders 93,798 + 113,562 + 102,535 + 128,989; Opus reviewer 177,527) | about 1.6 of 12 | the stage 1 API, commits `668ee1c`, `51649e3`, `1effad3` |
