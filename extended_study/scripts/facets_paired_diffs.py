#!/usr/bin/env python3
"""facets_paired_diffs.py -- paired-bootstrap intervals for score differences, and the
main-dimension profile restricted to the five tasks that have a correctness measure.

    python3 facets_paired_diffs.py --runs runs_tok16384 --out analysis_outputs_rerun
"""
import argparse, collections, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facets_analysis as fa

ap = argparse.ArgumentParser()
ap.add_argument('--runs', required=True); ap.add_argument('--out', required=True)
ap.add_argument('--bootstrap', type=int, default=10000); ap.add_argument('--seed', type=int, default=20261111)
args = ap.parse_args()
os.makedirs(args.out, exist_ok=True)
D = fa.build(fa.load_runs(args.runs)); M = D.models
comps = fa.composites(D); fin = fa.final_scores(D, comps)
rng = np.random.default_rng(args.seed)
overlap, note = fa.humaneval_overlap(D)
boot, _ = fa.bootstrap(D, collections.OrderedDict([('published', comps)]), args.bootstrap, rng, overlap)
b = boot['published']
rows = []
for i in range(len(M)):
    for j in range(i + 1, len(M)):
        d = 100 * (b[i] - b[j]); lo, hi = np.percentile(d, [2.5, 97.5])
        rows.append([M[i], M[j], 'yes' if j == i + 1 else 'no', '%.2f' % (100 * (fin[i] - fin[j])), '%.2f' % lo, '%.2f' % hi,
                     '%.3f' % float((d > 0).mean()), 'no' if lo <= 0 <= hi else 'yes'])
fa.write_csv(os.path.join(args.out, '20_paired_differences.csv'),
             ['higher_model', 'lower_model', 'adjacent', 'difference_points', 'ci95_low', 'ci95_high',
              'share_of_resamples_above_zero', 'interval_excludes_zero'], rows)
core = fa.composites(D, dim_w=fa.core_only_profile(D))
six = fa.final_scores(D, core)
five = fa.final_scores(D, {t: core[t] for t in D.tasks if t != 'code_review'})
fa.write_csv(os.path.join(args.out, '21_main_dimension_profiles.csv'),
             ['model', 'published_pct', 'main_dimension_six_tasks_pct', 'rank', 'main_dimension_five_tasks_pct', 'rank_five'],
             [[m, '%.2f' % (100 * fin[i]), '%.2f' % (100 * six[i]), int(fa.ranks_of(six)[i]), '%.2f' % (100 * five[i]),
               int(fa.ranks_of(five)[i])] for i, m in enumerate(M)])
print(note); print('seed', args.seed, 'resamples', args.bootstrap)
for r in rows:
    if r[2] == 'yes' or r[7] == 'no': print(r)
print('Kendall tau, five-task main-dimension profile vs published: %.3f' % fa.kendall_tau(fin, five))
