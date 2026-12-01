# Budget calibration log — erelong

One row per lead session that ran workers, written before its handoff (budget block in
`docs/bbq/2026-11-30-m1.md`). K starts at 0.79M tokens per point; the aim is to learn the real K.

| date | session | meter reading start / end | lead context (est.) | workers' tokens | ledger points (tokens ÷ K × 1.5) | landed |
|---|---|---|---|---|---|---|
| 2026-11-30 | M1 stage 1, lead Sonnet 5.5 high | start not given; end 15% on 2026-12-01 (14% when the review runbook was asked for). This terminal has no usage tool; the end reading also covers the review runbook and curl checks run after the stage was pushed | about 250k (an estimate, not a count) | 616,411 (builders 93,798 + 113,562 + 102,535 + 128,989; Opus reviewer 177,527) | about 1.6 of 12 | the stage 1 API, commits `668ee1c`, `51649e3`, `1effad3` |
| 2026-12-01 | M1 stage 2, lead Sonnet 5.5 high | start: none taken; the stage 1 row's end reading was 15% (2026-12-01); end 20% (2026-12-01, Chris Wells: "current meter is 20%"), so about 5 points moved across this session. This terminal has no usage tool; the meter may also count other use | about 200k (an estimate, not a count) | 628,312 (backend 97,388 + web foundation 157,149 + board screens 189,839 + card page 183,936) | about 1.6 of 12 by the formula; the meter says about 5 (so the formula undercounts about threefold: 828k tokens at 5 points would be K near 0.25M, against the 0.79M it starts with) | the look sheet (two drafts), ADR-024, and stage 2: commits `f327baa`, `1fcdc84`, `5c67542`, `0242dbc` |
