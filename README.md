# Pi on Claude Opus 5.5 — Kaggle Agent Harness entry

Entry for Kaggle's **Physical-Engineering's Last Exam** (Agent Harness track):
a coding agent that solves physical-engineering tasks (IFC/BIM modelling,
electrical and mechanical design checks, validation memos) inside per-task
containers.

**Writeup:** https://www.kaggle.com/competitions/physical-engineerings-last-exam/writeups/pi-on-claude-opus-5-5-a-coding-agent-for-physical

## Headline result

Dev-set score **0.4912** (29 tasks; bootstrap 95% CI [0.38, 0.60]).
Longer runs score worse: steps and reward correlate at −0.35
(Spearman −0.37). Tasks finishing in 60–99 steps averaged 0.585; tasks
past 100 steps averaged 0.313. All four zero scores are harness-side
failures a model-independent contract check catches before `done`
(replayed counterfactually in the writeup, §1).

## What Pi is

The entry is the organizers' Pi sample harness, submitted unchanged:
headless Pi 1.1.0 driving Claude Opus 5.5. `serve.py` hands each task to
`harness.solve`, which spawns one Pi session per task. Pi runs in the
serve container; task files live in a separate task container, and
`task-tools.ts` replaces Pi's `read`/`write`/`edit`/`bash` tools with
versions operating there through `taskbridge.py`'s Relay, which also
proxies the task's MCP servers. Thinking is `max`; the harness stops Pi
90 seconds before the task deadline.

| File | Role |
|---|---|
| `submission.yaml` | entry metadata (model, harness name, author) |
| `serve.py` | per-task entry point |
| `harness.py` | spawns and configures the Pi session |
| `task-tools.ts` | container-side tool implementations |
| `taskbridge.py` | serve↔task relay (files, exec, MCP) |
| `package.json`, `package-lock.json` | Pi runtime dependencies |
| `requirements.txt` | Python dependencies |
| `AGENTS.md` | harness build/run protocol for the kit |

## Reproducing the analysis

Every number in the writeup is recomputed from the committed
`artifacts/` by a standard-library-only script:

```bash
python3 analysis/reproduce_stats.py     # writes analysis/stats.json,
                                        # analysis/results_table.csv, analysis/RESULTS.md
python3 analysis/build_figures.py       # regenerates figures/figure2-*.png,
                                        # figures/figure3-*.png (needs matplotlib)
```

`analysis/RESULTS.md` is the 29-task results table with the headline
statistics; `analysis/stats.json` holds every statistic the writeup
cites, including the counterfactual replay checks. The domain/grading
metadata embedded in the script can be cross-checked against the
competition kit: `python3 analysis/reproduce_stats.py --dev-set <path-to-dev_set.yaml>`.

## Repository layout

- `artifacts/` — the scored dev-set run (template authors' run,
  2026-10-20, runs `b96-r1` + `run3b`): per-task `reward.json`,
  `trajectory.json`, deliverables, and `manifest.json` recording the
  harness tree digest and per-file blob hashes.
- `analysis/` — reproduction script, statistics, and results table
  (added after the run; see below).
- `figures/` — writeup Figures 2/3 as SVG (regenerated from
  `analysis/stats.json` by `analysis/build_figures.py`, which also
  writes the PNGs uploaded to the Kaggle Media Gallery).
- harness sources listed above.

## Provenance

The artifacts were produced by the harness at the submitted commit.
After the run, the only repository changes are this README and the
added `analysis/` and `figures/` files; every behaviour-relevant
harness file is byte-identical to the blob hashes in
`artifacts/manifest.json` (verified — see the writeup's Limitations).
The kit's digest check will note the added files; the reproduction run
still exercises the identical harness.

License: see `LICENSE` (Apache 2.0, from the organizers' template).
