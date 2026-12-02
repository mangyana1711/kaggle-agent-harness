#!/usr/bin/env python3
"""Recompute every number cited in the writeup from the committed artifacts.

Usage (from the repository root, or anywhere):
    python3 analysis/reproduce_stats.py [--root <repo-root>]

Reads only committed data: artifacts/manifest.json, each task's
trajectory.json and final_message.md, the fire memo .docx (parsed as
XML text), and the two MEP solution.py deliverables (parsed as text
for the contract census; never executed). Domain / grading-type /
deliverable metadata is embedded below from the public dev set
definition (ple/eval/dev_set.yaml, tasks_revision
b3857a3fea39a695e18f845d4a88f29442e96e75); pass --dev-set <path> to
read it from that file instead and cross-check the embedded table.

Metric definitions (also stated in the writeup):
- Near-duplicate call: a tool call whose (tool name, command-or-target
  with digits masked) skeleton already occurred earlier in the same
  task. Masking digits treats re-runs of the same check with tweaked
  numbers as repeats; exact duplicates are reported separately.
- Loop-breaker trigger: some skeleton occurs at least 3 times.
- Contract census (MEP tasks): the brief requires placement-matrix
  translations in metres; the census compares the placements the
  submitted script writes (derived statically from its literals)
  against the hall size in metres.
- Done-sanity check: fires when a task ends with no deliverable files
  or with a non-final final message ("[tool call]", or ending in
  "Let me check ...").

Outputs: prints all statistics, writes analysis/stats.json and
analysis/results_table.csv under the repository root.
Pure standard library; bootstrap uses a fixed seed.
"""

import argparse
import csv
import json
import math
import os
import random
import re
import sys
import zipfile
from collections import Counter, defaultdict

BOOT_SEED = 20261202
BOOT_N = 10000

# task id -> (domain, grading, deliverables) from ple/eval/dev_set.yaml.
DEV_META = {
    "backfeed-energization-reply": ("Electrical", "rubric", ['/filesystem/', '/app/output/', '/app/tools/.apps_data/']),
    "cooling-water-flush-plan": ("Mechanical", "checks", ['/filesystem/final_batch4__mechanical_task5_pcw_flush_mop__blind/output/submission.zip']),
    "data-center-site-model": ("Civil", "checks", ['/app/files/frontier__DCBim__p6_002/submission/model.ifc']),
    "data-hall-device-takeoff": ("Electrical", "checks", ['/filesystem/final_batch4__electrical_task17_ec_0205_d100__blind/output/submission.zip']),
    "data-hall-mep-routing": ("Mechanical", "checks", ['/app/files/dc_model__hall_seed000_d000__mep_routing/output/solution.py']),
    "data-hall-mep-routing-offset": ("Mechanical", "checks", ['/app/files/dc_model__hall_seed005_d100__mep_routing/output/solution.py']),
    "division-26-specifications": ("Electrical", "checks", ['/filesystem/final_batch4__electrical_task8_electrical_specs__blind/output/submission.zip']),
    "emergency-spillway-check": ("Civil", "rubric", ['/filesystem/', '/app/output/', '/app/tools/.apps_data/']),
    "engineers-estimate-check": ("Civil", "rubric", ['/filesystem/', '/app/output/', '/app/tools/.apps_data/']),
    "eor-review-corrections": ("Structural", "checks-judge", ['/filesystem/dc_structural__eor_revision__blind/output/submission.zip']),
    "fill-compaction-acceptance": ("Civil", "rubric", ['/filesystem/', '/app/output/', '/app/tools/.apps_data/']),
    "fire-solve-convergence": ("Mechanical", "rubric", ['/filesystem/', '/app/output/', '/app/tools/.apps_data/']),
    "fire-test-validation-memo": ("Mechanical", "rubric", ['/app/files/']),
    "footing-settlement-verification": ("Civil", "rubric", ['/filesystem/', '/app/output/', '/app/tools/.apps_data/']),
    "foundation-strategy": ("Civil", "checks-judge", ['/filesystem/dc_structural__foundation_strategy__blind/output/submission.zip']),
    "frame-extension-method": ("Civil", "checks", ['/filesystem/field_eng__constructability_4d__blind/output/submission.zip']),
    "heat-rejection-life-cycle-cost": ("Mechanical", "checks", ['/filesystem/final_batch4__mechanical_task3_ct_heat_lcc__blind/output/submission.zip']),
    "landscape-sheet-revision": ("Civil", "rubric", ['/app/files/']),
    "les-mesh-resolution": ("Mechanical", "rubric", ['/filesystem/', '/app/output/', '/app/tools/.apps_data/']),
    "lv-cable-sizing": ("Electrical", "checks-judge", ['/filesystem/electrical__lv_cable_sizing__blind/output/submission.zip']),
    "mv-conveyance-study": ("Electrical", "checks", ['/filesystem/final_batch4__electrical_task12_conveyance_study__blind/output/submission.zip']),
    "permission-to-operate-memo": ("Electrical", "rubric", ['/filesystem/', '/app/output/', '/app/tools/.apps_data/']),
    "pre-application-capacity-response": ("Electrical", "rubric", ['/filesystem/', '/app/output/', '/app/tools/.apps_data/']),
    "roof-deck-design": ("Structural", "checks", ['/filesystem/final_batch4__structural_task7_roof_deck_design__blind/output/submission.zip']),
    "seismic-diaphragm-shear": ("Structural", "checks", ['/filesystem/final_batch4__structural_task6_seismic_diaphragm_shear__blind/output/submission.zip']),
    "shoring-design-verification": ("Civil", "rubric", ['/filesystem/', '/app/output/', '/app/tools/.apps_data/']),
    "solar-supplemental-review": ("Electrical", "rubric", ['/filesystem/', '/app/output/', '/app/tools/.apps_data/']),
    "solar-witness-test-package": ("Electrical", "rubric", ['/filesystem/', '/app/output/', '/app/tools/.apps_data/']),
    "wind-diaphragm-shear": ("Structural", "checks", ['/filesystem/final_batch4__structural_task5_wind_diaphragm_shear__blind/output/submission.zip']),
}

PATTERN1 = {"data-hall-mep-routing", "data-hall-mep-routing-offset"}
PATTERN2 = {"foundation-strategy"}
PATTERN3 = {"solar-witness-test-package"}

WRITE_TOOLS = {"write", "write_file", "edit"}
REDIR_RE = re.compile(r"(?<![0-9&])>>?\s*(?!/dev/null|&)([^\s;|&]+)")
TEE_RE = re.compile(r"\btee\s+(?:-a\s+)?([^\s;|&]+)")
CPMV_RE = re.compile(r"\b(?:cp|mv)\s+(?:-\S+\s+)*\S+\s+([^\s;|&]+)")
PYOPEN_RE = re.compile(r"open\(\s*['\"]([^'\"]+)['\"]\s*,\s*['\"][wa]")
ZIP_RE = re.compile(r"\bzip\s+(?:-\S+\s+)*([^\s;|&]+\.zip)")
HEREDOC_WRITE_RE = re.compile(r"(?:cat|tee)\s*>>?\s*([^\s;|&]+)\s*<<")


def mean(xs):
    return sum(xs) / len(xs)


def pearson(xs, ys):
    mx, my = mean(xs), mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
    return num / den


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def spearman(xs, ys):
    return pearson(ranks(xs), ranks(ys))


def bootstrap_ci(xs, rng, n=BOOT_N):
    if len(xs) == 1:
        return (xs[0], xs[0])
    means = sorted(mean([xs[rng.randrange(len(xs))] for _ in xs]) for _ in range(n))
    return (means[int(0.025 * n)], means[int(0.975 * n)])


def load_dev_set(path):
    """Minimal parser for dev_set.yaml task entries."""
    meta, cur = {}, None
    for line in open(path):
        m = re.match(r"- id:\s*(\S+)", line)
        if m:
            cur = m.group(1)
            meta[cur] = {}
            continue
        if cur:
            m = re.match(r"\s+domain:\s*(.+?)\s*$", line)
            if m:
                meta[cur]["domain"] = m.group(1).replace(" engineering", "")
            m = re.match(r"\s+grading:\s*(\S+)", line)
            if m:
                meta[cur]["grading"] = m.group(1)
            m = re.match(r"\s+deliverables:\s*\[(.*)\]", line)
            if m:
                meta[cur]["deliverables"] = [d.strip() for d in m.group(1).split(",")]
    out = {}
    for k, v in meta.items():
        # dev_set lists some deliverables twice (two container roots); keep first per basename
        seen, dels = set(), []
        for d in v["deliverables"]:
            b = d.rstrip("/").split("/")[-1]
            if b not in seen:
                seen.add(b)
                dels.append(d)
        out[k] = (v["domain"], v["grading"], dels)
    return out


def skeleton(name, args):
    """Near-duplicate key: tool + command/target with digits masked."""
    cmd = args.get("command") if isinstance(args, dict) else None
    if cmd:
        c = re.sub(r"^\s*cd\s+\S+\s*&&\s*", "", cmd)
        c = re.sub(r"\s+", " ", c).strip()
        return (name, re.sub(r"\d+", "#", c))
    target = ""
    if isinstance(args, dict):
        target = args.get("path") or args.get("file_path") or ""
    return (name, re.sub(r"\d+", "#", target))


def write_targets(name, args):
    out = []
    if name in WRITE_TOOLS:
        out.append((args or {}).get("path") or (args or {}).get("file_path") or "")
    elif name in ("bash", "exec"):
        cmd = (args or {}).get("command", "") or ""
        for rx in (HEREDOC_WRITE_RE, TEE_RE, REDIR_RE, CPMV_RE, ZIP_RE, PYOPEN_RE):
            for m in rx.finditer(cmd):
                t = m.group(1).strip("'\"")
                if t and t != "/dev/null" and not t.startswith("&"):
                    out.append(t)
    return out


def docx_text(path):
    z = zipfile.ZipFile(path)
    xml = z.read("word/document.xml").decode("utf-8", "ignore")
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", xml))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=None)
    ap.add_argument("--dev-set", default=None)
    args = ap.parse_args()

    root = args.root
    if root is None:
        here = os.path.dirname(os.path.abspath(__file__))
        for cand in (os.getcwd(), os.path.dirname(here), here):
            if os.path.isdir(os.path.join(cand, "artifacts")):
                root = cand
                break
    if root is None or not os.path.isdir(os.path.join(root, "artifacts")):
        sys.exit("artifacts/ not found; pass --root")
    art = os.path.join(root, "artifacts")
    manifest = json.load(open(os.path.join(art, "manifest.json")))
    tasks_meta = manifest["tasks"]

    if args.dev_set:
        ext = load_dev_set(args.dev_set)
        assert ext == DEV_META, f"embedded metadata disagrees with {args.dev_set}"
        print("dev-set metadata cross-check: OK")

    rows = []
    for tid, t in sorted(tasks_meta.items()):
        traj = json.load(open(os.path.join(art, tid, "trajectory.json")))
        steps = traj["steps"]
        fm = traj.get("final_metrics") or {}
        calls = [(s.get("step_id"), tc.get("function_name"), tc.get("arguments") or {})
                 for s in steps for tc in (s.get("tool_calls") or [])]
        exact_seen, skel_seen = set(), set()
        exact_dups = near_dups = 0
        skel_counts = Counter()
        for _, name, a in calls:
            ek = (name, json.dumps(a, sort_keys=True))
            if ek in exact_seen:
                exact_dups += 1
            exact_seen.add(ek)
            sk = skeleton(name, a)
            skel_counts[sk] += 1
            if sk in skel_seen:
                near_dups += 1
            skel_seen.add(sk)
        domain, grading, deliverables = DEV_META[tid]
        file_dels = [d for d in deliverables if not d.endswith("/")]
        first_write = first_deliv_write = None
        for s in steps:
            for tc in (s.get("tool_calls") or []):
                for tgt in write_targets(tc.get("function_name"), tc.get("arguments") or {}):
                    if first_write is None:
                        first_write = s.get("step_id")
                    base = tgt.rstrip("/").split("/")[-1]
                    if first_deliv_write is None and any(
                            base == d.rstrip("/").split("/")[-1] for d in file_dels):
                        first_deliv_write = s.get("step_id")
        reward = t["reward"]
        if reward == 1.0:
            pattern = "perfect"
        elif tid in PATTERN1:
            pattern = "P1 self-validated, contract gate failed"
        elif tid in PATTERN2:
            pattern = "P2 tool-call loop, no delivery"
        elif tid in PATTERN3:
            pattern = "P3 cut short mid-investigation"
        else:
            pattern = "P4 constraint misses / partial credit"
        rows.append({
            "task": tid, "domain": domain, "grading": grading, "run": t["run"],
            "reward": reward, "steps": fm.get("total_steps"),
            "tool_calls": len(calls), "exact_duplicates": exact_dups,
            "near_duplicates": near_dups,
            "near_dup_rate": (near_dups / len(calls)) if calls else 0.0,
            "max_skeleton_repeat": max(skel_counts.values()) if skel_counts else 0,
            "read_calls": sum(1 for _, n, _ in calls if n in ("read", "read_file")),
            "first_write_step": first_write,
            "first_deliverable_write_step": first_deliv_write,
            "deliverable_files": len(t["files"]),
            "prompt_tokens": fm.get("total_prompt_tokens"),
            "completion_tokens": fm.get("total_completion_tokens"),
            "cached_tokens": fm.get("total_cached_tokens"),
            "pattern": pattern,
        })

    rng = random.Random(BOOT_SEED)
    rewards = [r["reward"] for r in rows]
    steps_l = [r["steps"] for r in rows]
    out = {"n_tasks": len(rows)}

    out["dev_score"] = mean(rewards)
    out["dev_score_ci95"] = bootstrap_ci(rewards, rng)
    out["pearson_steps_reward"] = pearson(steps_l, rewards)
    out["spearman_steps_reward"] = spearman(steps_l, rewards)

    bands = {"under_60": [], "60_99": [], "100_plus": []}
    for r in rows:
        bands["under_60" if r["steps"] < 60 else "60_99" if r["steps"] < 100 else "100_plus"].append(r)
    out["bands"] = {name: {"n": len(rs), "mean": mean([r["reward"] for r in rs]),
                           "ci95": bootstrap_ci([r["reward"] for r in rs], rng)}
                    for name, rs in bands.items()}

    out["perfect"] = [(r["task"], r["steps"]) for r in rows if r["reward"] == 1.0]
    out["zeros"] = [(r["task"], r["steps"]) for r in rows if r["reward"] == 0.0]
    out["n_0.2_0.5"] = sum(1 for r in rows if 0.2 <= r["reward"] <= 0.5)
    p4 = [r for r in rows if r["pattern"].startswith("P4")]
    out["p4"] = {"n": len(p4), "min": min(r["reward"] for r in p4),
                 "max": max(r["reward"] for r in p4),
                 "two_lowest": sorted(r["reward"] for r in p4)[:2],
                 "by_grading": dict(Counter(r["grading"] for r in p4))}

    # near-duplicate (loop) analysis
    ndr = [r["near_dup_rate"] for r in rows]
    out["near_dup"] = {
        "pearson": pearson(ndr, rewards), "spearman": spearman(ndr, rewards),
        "rate_lt0.4": {"n": sum(1 for r in rows if r["reward"] < 0.4),
                       "mean": mean([r["near_dup_rate"] for r in rows if r["reward"] < 0.4])},
        "rate_ge0.8": {"n": sum(1 for r in rows if r["reward"] >= 0.8),
                       "mean": mean([r["near_dup_rate"] for r in rows if r["reward"] >= 0.8])},
        "mep": {r["task"]: r["near_duplicates"] for r in rows if r["task"] in PATTERN1},
        "perfect": {r["task"]: r["near_duplicates"] for r in rows if r["reward"] == 1.0},
        "takeoff": next({"near_dups": r["near_duplicates"], "reads": r["read_calls"],
                         "steps": r["steps"], "reward": r["reward"]}
                        for r in rows if r["task"] == "data-hall-device-takeoff"),
        "loop_breaker_3x": {
            "tasks_triggering": sum(1 for r in rows if r["max_skeleton_repeat"] >= 3),
            "zeros_triggering": sum(1 for r in rows if r["reward"] == 0.0 and r["max_skeleton_repeat"] >= 3),
            "perfect_triggering": sum(1 for r in rows if r["reward"] == 1.0 and r["max_skeleton_repeat"] >= 3),
            "lt0.4_triggering": sum(1 for r in rows if r["reward"] < 0.4 and r["max_skeleton_repeat"] >= 3),
            "ge0.8_triggering": sum(1 for r in rows if r["reward"] >= 0.8 and r["max_skeleton_repeat"] >= 3),
        },
    }

    fw = [(r["first_write_step"], r["reward"]) for r in rows if r["first_write_step"] is not None]
    out["first_write"] = {
        "n_detected": len(fw),
        "pearson_any_write": pearson([x[0] for x in fw], [x[1] for x in fw]),
        "deliverable_write_steps": {r["task"]: r["first_deliverable_write_step"]
                                    for r in rows if r["first_deliverable_write_step"] is not None},
    }

    def split(key):
        groups = defaultdict(list)
        for r in rows:
            groups[r[key]].append(r["reward"])
        return {k: {"n": len(v), "mean": mean(v), "ci95": bootstrap_ci(v, rng)}
                for k, v in sorted(groups.items())}
    out["by_domain"] = split("domain")
    out["by_grading"] = split("grading")

    n = len(rows)
    b100, b60 = out["bands"]["100_plus"]["mean"], out["bands"]["60_99"]["mean"]
    out["headroom"] = {
        "zeros_to_0.3": 4 * 0.3 / n, "zeros_to_0.5": 4 * 0.5 / n,
        "band100_to_band60": len(bands["100_plus"]) * (b60 - b100) / n,
        "score_if_band100_lifted": out["dev_score"] + len(bands["100_plus"]) * (b60 - b100) / n,
    }

    tok = [r for r in rows if r["prompt_tokens"]]
    out["tokens"] = {
        "tasks": [r["task"] for r in tok],
        "prompt_total": sum(r["prompt_tokens"] for r in tok),
        "completion_total": sum(r["completion_tokens"] for r in tok),
        "per_task": {r["task"]: {"prompt": r["prompt_tokens"], "completion": r["completion_tokens"],
                                 "cached_frac": r["cached_tokens"] / r["prompt_tokens"],
                                 "ratio": r["prompt_tokens"] / r["completion_tokens"],
                                 "reward": r["reward"]} for r in tok},
    }

    # ---- contract census replay (static; solution.py parsed, not executed) ----
    def sol_src(tid):
        rel = list(tasks_meta[tid]["files"])[0]
        return rel, open(os.path.join(art, tid, "files", rel)).read()

    census = {}
    for tid in sorted(PATTERN1):
        traj = json.load(open(os.path.join(art, tid, "trajectory.json")))
        brief = traj["steps"][0]["message"]
        rel, src = sol_src(tid)
        e = {"deliverable": rel,
             "brief_requires_metre_placements": "placement-matrix translations in metres" in brief,
             "placement_writes_unscaled_mm": False, "first_rack_placement_mm": None,
             "room_m": None}
        if tid == "data-hall-mep-routing":
            e["placement_writes_unscaled_mm"] = bool(re.search(
                r"placements are written directly as IfcAxis2Placement3D in project units \(mm\)", src))
            m = re.search(r"ROOM_X,\s*ROOM_Y\s*=\s*([\d.]+),\s*([\d.]+)", src)
            e["room_m"] = [float(m.group(1)) / 1000, float(m.group(2)) / 1000]
            tile = float(re.search(r"TILE\s*=\s*([\d.]+)", src).group(1))
            row_a_y = float(re.search(r'ROWS\s*=\s*\[\s*#.*?\n\s*\("A",\s*([\d.]+)', src, re.S).group(1))
            cab_w = float(re.search(r'CAB\s*=\s*\{"C1":\s*\(([\d.]+),', src).group(1))
            e["first_rack_placement_mm"] = [3 * tile + cab_w / 2.0, row_a_y, 0.0]
        else:
            # offset: placement() passes mm coordinates to IfcAxis2Placement3D unscaled
            e["placement_writes_unscaled_mm"] = (
                "createIfcAxis2Placement3D(P3(*o)" in src
                and "units: millimetre project length unit" in src)
            m = re.search(r"ROOM\s*=\s*\[(.*?)\]", src, re.S)
            pts = [float(x) for x in re.findall(r"[\d.]+", m.group(1))]
            e["room_m"] = [max(pts[0::2]) / 1000, max(pts[1::2]) / 1000]
            tile = float(re.search(r"TILE\s*=\s*([\d.]+)", src).group(1))
            row_a = re.search(r'dict\(row="A",\s*cl=([\d.]+).*?first="([A-Z]+)\d+"', src, re.S)
            col = 0
            for ch in row_a.group(2):
                col = col * 26 + (ord(ch) - 64)
            e["first_rack_placement_mm"] = [(col - 1) * tile + 300.0, float(row_a.group(1)), 0.0]
        e["census_fires"] = bool(
            e["brief_requires_metre_placements"] and e["placement_writes_unscaled_mm"]
            and e["first_rack_placement_mm"][0] > e["room_m"][0])
        census[tid] = e
    out["mep_census"] = census

    # MEP background census (routing script literals)
    _, src = sol_src("data-hall-mep-routing")
    rows_qty = [int(x) for x in re.findall(
        r'\("[A-F]",\s*[\d.]+,\s*"(?:NORTH|SOUTH)",\s*"[^"]+",\s*(\d+),', src)]
    cu = sum(len(re.findall(r"\bCU\b", seq)) for seq in re.findall(
        r'\("[A-F]",\s*[\d.]+,\s*"(?:NORTH|SOUTH)",\s*"([^"]+)",', src))
    perim = len(re.findall(r'\("CRAH-\d+",\s*"[A-Z]+\d+"\)', src))
    out["mep_background"] = {
        "racks": sum(rows_qty), "inrow_crahs": cu, "perimeter_crahs": perim,
        "crahs_total": cu + perim,
        "ceiling_heads": int(re.search(r'CEILING"\]\) == (\d+)', src).group(1)),
        "inaisle_heads": int(re.search(r'IN-AISLE"\]\) == (\d+)', src).group(1)),
        "rack_typing": "IfcFurniture" in src and 'ObjectType="Rack"' in src and "Pset_DCM_Rack" in src,
    }
    out["mep_background"]["sprinkler_heads_total"] = (
        out["mep_background"]["ceiling_heads"] + out["mep_background"]["inaisle_heads"])

    # ---- done-sanity replay ----
    def final_message(tid):
        p = os.path.join(art, tid, "final_message.md")
        return open(p).read() if os.path.exists(p) else ""
    ds = {}
    for r in rows:
        fm_text = final_message(r["task"]).strip()
        non_final = (fm_text == "[tool call]"
                     or bool(re.search(r"Let me (check|look|see)\b[^.]*\.\s*$", fm_text)))
        ds[r["task"]] = {"deliverable_files": r["deliverable_files"],
                         "existence_check_fires": r["deliverable_files"] == 0,
                         "non_final_message": non_final,
                         "done_sanity_fires": r["deliverable_files"] == 0 or non_final,
                         "reward": r["reward"]}
    out["done_sanity"] = {
        "zeros_caught_by_existence": sum(1 for v in ds.values() if v["reward"] == 0.0 and v["existence_check_fires"]),
        "zeros_caught_by_done_sanity": sum(1 for v in ds.values() if v["reward"] == 0.0 and v["done_sanity_fires"]),
        "scored_tasks_false_firing": [k for k, v in ds.items() if v["reward"] > 0 and v["done_sanity_fires"]],
        "per_zero": {k: v for k, v in ds.items() if v["reward"] == 0.0},
    }
    out["combined_catch"] = {
        "census_fires_both_mep": all(census[t]["census_fires"] for t in PATTERN1),
        "zeros_caught_total": sum(1 for t in PATTERN1 if census[t]["census_fires"])
        + out["done_sanity"]["zeros_caught_by_done_sanity"],
    }

    # ---- Pattern 3 / Pattern 2 evidence ----
    traj = json.load(open(os.path.join(art, "solar-witness-test-package", "trajectory.json")))
    blob = json.dumps(traj)
    obs = [len(json.dumps(s.get("observation"))) for s in traj["steps"] if s.get("observation")]
    out["pattern3"] = {"steps": traj["final_metrics"]["total_steps"],
                       "tools_list_calls": blob.count("tools/list"),
                       "mcp_mentions": blob.count("MCP"),
                       "max_observation_bytes": max(obs),
                       "final_message_tail": final_message("solar-witness-test-package").strip()[-80:]}
    traj = json.load(open(os.path.join(art, "foundation-strategy", "trajectory.json")))
    out["pattern2"] = {"steps": traj["final_metrics"]["total_steps"],
                       "tool_call_steps": sum(1 for s in traj["steps"] if s.get("tool_calls")),
                       "tool_calls": sum(len(s.get("tool_calls") or []) for s in traj["steps"]),
                       "final_message": final_message("foundation-strategy").strip()}

    # ---- fire memo checks ----
    fm_fire = final_message("fire-test-validation-memo")
    m = re.search(r"Items ([\d, and]+) stay open", fm_fire)
    docx = docx_text(os.path.join(
        art, "fire-test-validation-memo", "files",
        "app/files/output/CFDME-2025-041_E119_validation_memo_revA.docx"))
    out["fire"] = {
        "reward": tasks_meta["fire-test-validation-memo"]["reward"],
        "steps": next(r["steps"] for r in rows if r["task"] == "fire-test-validation-memo"),
        "open_items": [int(x) for x in re.findall(r"\d+", m.group(1))] if m else None,
        "hash_mismatch_flagged": "hash recorded in the mesh log doesn't match" in fm_fire,
        "docx_flags_12.4_open": ("12.4 Pa windward peak equals the basis memo's 12.4 psf (594 Pa)" in docx),
    }

    print(json.dumps(out, indent=1, default=str))

    stats_path = os.path.join(root, "analysis", "stats.json")
    os.makedirs(os.path.dirname(stats_path), exist_ok=True)
    json.dump(out, open(stats_path, "w"), indent=1, default=str)
    csv_path = os.path.join(root, "analysis", "results_table.csv")
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["task", "domain", "grading", "run", "steps", "reward",
                    "tool_calls", "near_duplicate_calls", "near_dup_rate",
                    "first_deliverable_write_step", "deliverable_files", "pattern"])
        for r in sorted(rows, key=lambda r: (-r["reward"], r["task"])):
            w.writerow([r["task"], r["domain"], r["grading"], r["run"], r["steps"],
                        f'{r["reward"]:.4f}', r["tool_calls"], r["near_duplicates"],
                        f'{r["near_dup_rate"]:.3f}',
                        r["first_deliverable_write_step"] or "",
                        r["deliverable_files"], r["pattern"]])
    print(f"\nwrote {stats_path}\nwrote {csv_path}")

    md_path = os.path.join(root, "analysis", "RESULTS.md")
    with open(md_path, "w") as f:
        f.write("# Dev-set results (recomputed from artifacts/)\n\n")
        f.write(f"Dev score **{out['dev_score']:.4f}** over {out['n_tasks']} tasks "
                f"(bootstrap 95% CI [{out['dev_score_ci95'][0]:.2f}, {out['dev_score_ci95'][1]:.2f}]); "
                f"steps-vs-reward Pearson r = {out['pearson_steps_reward']:.2f}, "
                f"Spearman = {out['spearman_steps_reward']:.2f}. "
                "Regenerate with `python3 analysis/reproduce_stats.py`.\n\n")
        f.write("| Task | Domain | Grading | Run | Steps | Reward | Near-dup calls | Pattern |\n")
        f.write("|---|---|---|---|---:|---:|---:|---|\n")
        for r in sorted(rows, key=lambda r: (-r["reward"], r["task"])):
            f.write(f"| {r['task']} | {r['domain']} | {r['grading']} | {r['run']} | "
                    f"{r['steps']} | {r['reward']:.4f} | {r['near_duplicates']} | {r['pattern']} |\n")
        f.write("\nNear-duplicate call: same tool and same command/target skeleton "
                "(digits masked) as an earlier call in the same task. "
                "Full statistics: `analysis/stats.json`; machine-readable table: "
                "`analysis/results_table.csv`.\n")
    print(f"wrote {md_path}")


if __name__ == "__main__":
    main()
