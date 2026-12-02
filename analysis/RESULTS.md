# Dev-set results (recomputed from artifacts/)

Dev score **0.4912** over 29 tasks (bootstrap 95% CI [0.38, 0.60]); steps-vs-reward Pearson r = -0.35, Spearman = -0.37. Regenerate with `python3 analysis/reproduce_stats.py`.

| Task | Domain | Grading | Run | Steps | Reward | Near-dup calls | Pattern |
|---|---|---|---|---:|---:|---:|---|
| backfeed-energization-reply | Electrical | rubric | b96-r1 | 69 | 1.0000 | 9 | perfect |
| data-center-site-model | Civil | checks | run3b | 39 | 1.0000 | 1 | perfect |
| permission-to-operate-memo | Electrical | rubric | b96-r1 | 90 | 0.9091 | 14 | P4 constraint misses / partial credit |
| lv-cable-sizing | Electrical | checks-judge | b96-r1 | 76 | 0.9066 | 3 | P4 constraint misses / partial credit |
| landscape-sheet-revision | Civil | rubric | b96-r1 | 60 | 0.8571 | 11 | P4 constraint misses / partial credit |
| fire-test-validation-memo | Mechanical | rubric | b96-r1 | 65 | 0.8077 | 15 | P4 constraint misses / partial credit |
| frame-extension-method | Civil | checks | b96-r1 | 81 | 0.8063 | 0 | P4 constraint misses / partial credit |
| heat-rejection-life-cycle-cost | Mechanical | checks | b96-r1 | 115 | 0.6925 | 9 | P4 constraint misses / partial credit |
| fill-compaction-acceptance | Civil | rubric | b96-r1 | 58 | 0.6759 | 17 | P4 constraint misses / partial credit |
| fire-solve-convergence | Mechanical | rubric | b96-r1 | 65 | 0.6357 | 21 | P4 constraint misses / partial credit |
| emergency-spillway-check | Civil | rubric | b96-r1 | 68 | 0.6216 | 17 | P4 constraint misses / partial credit |
| engineers-estimate-check | Civil | rubric | b96-r1 | 39 | 0.5435 | 9 | P4 constraint misses / partial credit |
| les-mesh-resolution | Mechanical | rubric | b96-r1 | 41 | 0.5366 | 12 | P4 constraint misses / partial credit |
| footing-settlement-verification | Civil | rubric | b96-r1 | 66 | 0.5323 | 16 | P4 constraint misses / partial credit |
| shoring-design-verification | Civil | rubric | b96-r1 | 69 | 0.5164 | 17 | P4 constraint misses / partial credit |
| cooling-water-flush-plan | Mechanical | checks | b96-r1 | 111 | 0.4613 | 18 | P4 constraint misses / partial credit |
| data-hall-device-takeoff | Electrical | checks | b96-r1 | 151 | 0.3826 | 24 | P4 constraint misses / partial credit |
| mv-conveyance-study | Electrical | checks | b96-r1 | 90 | 0.3534 | 3 | P4 constraint misses / partial credit |
| division-26-specifications | Electrical | checks | b96-r1 | 137 | 0.3494 | 14 | P4 constraint misses / partial credit |
| seismic-diaphragm-shear | Structural | checks | b96-r1 | 94 | 0.3160 | 2 | P4 constraint misses / partial credit |
| wind-diaphragm-shear | Structural | checks | b96-r1 | 111 | 0.3159 | 8 | P4 constraint misses / partial credit |
| eor-review-corrections | Structural | checks-judge | b96-r1 | 125 | 0.3020 | 10 | P4 constraint misses / partial credit |
| roof-deck-design | Structural | checks | b96-r1 | 97 | 0.2857 | 2 | P4 constraint misses / partial credit |
| pre-application-capacity-response | Electrical | rubric | b96-r1 | 91 | 0.2308 | 24 | P4 constraint misses / partial credit |
| solar-supplemental-review | Electrical | rubric | b96-r1 | 54 | 0.2078 | 21 | P4 constraint misses / partial credit |
| data-hall-mep-routing | Mechanical | checks | run3b | 124 | 0.0000 | 50 | P1 self-validated, contract gate failed |
| data-hall-mep-routing-offset | Mechanical | checks | run3b | 160 | 0.0000 | 41 | P1 self-validated, contract gate failed |
| foundation-strategy | Civil | checks-judge | b96-r1 | 73 | 0.0000 | 8 | P2 tool-call loop, no delivery |
| solar-witness-test-package | Electrical | rubric | b96-r1 | 22 | 0.0000 | 0 | P3 cut short mid-investigation |

Near-duplicate call: same tool and same command/target skeleton (digits masked) as an earlier call in the same task. Full statistics: `analysis/stats.json`; machine-readable table: `analysis/results_table.csv`.
