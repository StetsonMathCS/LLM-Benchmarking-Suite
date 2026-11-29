#!/usr/bin/env python3
"""facets_repeats.py -- variation between repeated runs of the same configuration.

    python3 facets_repeats.py --runs runs_tok16384 runs_tok16384_pass2 runs_tok16384_pass3 \
        --low runs_tok4096 --out analysis_outputs_repeats

Each run folder holds one sub-folder per model. Records without a result count as zero (the lower-bound
rule used in the paper). Generation variability (between runs) is reported separately from the
record-level bootstrap (within a run).
"""
import argparse
import collections
import itertools
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facets_analysis as fa  # noqa: E402

BINARY = [('code_generation', 'reference_test_success'), ('bug_fixing', 'functional_correctness'),
          ('refactoring', 'functional_correctness'), ('translation', 'functional_correctness')]


def load(path):
    D = fa.build(fa.load_runs(path))
    comps = fa.composites(D)
    return D, comps, fa.final_scores(D, comps)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--runs', nargs='+', required=True)
    ap.add_argument('--low')
    ap.add_argument('--out', required=True)
    ap.add_argument('--bootstrap', type=int, default=10000)
    ap.add_argument('--seed', type=int, default=20261111)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    R = len(a.runs)
    runs = [load(p) for p in a.runs]
    D1 = runs[0][0]
    M = list(D1.models)                                   # order of the first run
    idx = [[D.models.index(m) for m in M] for D, _, _ in runs]
    for D, _, _ in runs:
        assert sorted(D.models) == sorted(M) and all(D.ids[t] == D1.ids[t] for t in D1.tasks)

    fin = np.array([[100 * f[idx[k][i]] for k, (_, _, f) in enumerate(runs)] for i in range(len(M))])   # models x runs
    rank = np.array([fa.ranks_of(fin[:, k]) for k in range(R)]).T
    mean, sd = fin.mean(1), fin.std(1, ddof=1)
    mrank = fa.ranks_of(mean)
    uns = np.array([[int(sum(D.unscored[t][idx[k][i]].sum() for t in D.tasks)) for k, (D, _, _) in enumerate(runs)] for i in range(len(M))])
    trn = np.array([[int(sum(D.trunc[t][idx[k][i]].sum() for t in D.tasks)) for k, (D, _, _) in enumerate(runs)] for i in range(len(M))])

    # record-level bootstrap of the first run (for comparison with the between-run spread)
    rng = np.random.default_rng(a.seed)
    overlap, _ = fa.humaneval_overlap(D1)
    boot1, _ = fa.bootstrap(D1, collections.OrderedDict([('published', runs[0][1])]), a.bootstrap, rng, overlap)
    lo1, hi1 = np.percentile(100 * boot1['published'], [2.5, 97.5], axis=1)

    fa.write_csv(os.path.join(a.out, '23_repeat_runs.csv'),
                 ['model'] + ['run%d_final_pct' % (k + 1) for k in range(R)] + ['mean_pct', 'sample_sd', 'min_pct', 'max_pct', 'range_points'] +
                 ['run%d_rank' % (k + 1) for k in range(R)] + ['rank_of_mean'] + ['run%d_unscored' % (k + 1) for k in range(R)] +
                 ['run%d_stopped_by_limit' % (k + 1) for k in range(R)] + ['run1_boot_ci95_low', 'run1_boot_ci95_high', 'run1_boot_halfwidth'],
                 [[m] + ['%.2f' % v for v in fin[i]] + ['%.2f' % mean[i], '%.2f' % sd[i], '%.2f' % fin[i].min(), '%.2f' % fin[i].max(),
                         '%.2f' % (fin[i].max() - fin[i].min())] + [int(v) for v in rank[i]] + [int(mrank[i])] + [int(v) for v in uns[i]] +
                  [int(v) for v in trn[i]] + ['%.2f' % lo1[i], '%.2f' % hi1[i], '%.2f' % ((hi1[i] - lo1[i]) / 2)] for i, m in enumerate(M)])

    # task means per run
    rows = []
    for t in D1.tasks:
        for i, m in enumerate(M):
            v = [100 * runs[k][1][t][idx[k][i]].mean() for k in range(R)]
            rows.append([t, m] + ['%.2f' % x for x in v] + ['%.2f' % np.mean(v), '%.2f' % np.std(v, ddof=1)])
    fa.write_csv(os.path.join(a.out, '23b_repeat_task_means.csv'),
                 ['task', 'model'] + ['run%d_pct' % (k + 1) for k in range(R)] + ['mean_pct', 'sample_sd'], rows)
    task_sd = {t: np.mean([float(r[-1]) for r in rows if r[0] == t]) for t in D1.tasks}

    # per-record composites averaged over the runs -> paired bootstrap of the run-averaged scores
    avg = {t: np.mean([runs[k][1][t][idx[k]] for k in range(R)], axis=0) for t in D1.tasks}
    rng = np.random.default_rng(a.seed)
    bavg, _ = fa.bootstrap(D1, collections.OrderedDict([('avg', avg)]), a.bootstrap, rng, overlap)
    order = list(np.argsort(-mean, kind='stable'))
    prow = []
    for x, y in zip(order[:-1], order[1:]):
        d = 100 * (bavg['avg'][x] - bavg['avg'][y])
        lo, hi = np.percentile(d, [2.5, 97.5])
        wins = int(sum(fin[x, k] > fin[y, k] for k in range(R)))
        prow.append([M[x], M[y], '%.2f' % (mean[x] - mean[y]), '%.2f' % lo, '%.2f' % hi, 'no' if lo <= 0 <= hi else 'yes',
                     '%d of %d' % (wins, R), '%.2f' % sd[x], '%.2f' % sd[y]])
    fa.write_csv(os.path.join(a.out, '23c_repeat_adjacent_pairs.csv'),
                 ['higher_mean_model', 'lower_mean_model', 'difference_of_means', 'record_boot_ci95_low', 'record_boot_ci95_high',
                  'interval_excludes_zero', 'runs_in_which_higher_model_scores_higher', 'sd_higher', 'sd_lower'], prow)

    # record-level agreement on the binary correctness checks
    frow = []
    for i, m in enumerate(M):
        tot = flip = 0
        per = []
        for t, d in BINARY:
            p = np.array([runs[k][0].dim[t][d][idx[k][i]] >= 1.0 for k in range(R)])
            f = int((p.any(0) & ~p.all(0)).sum())
            per.append(f)
            tot += p.shape[1]
            flip += f
        frow.append([m, tot, flip, '%.1f' % (100.0 * flip / tot)] + per)
    fa.write_csv(os.path.join(a.out, '23d_repeat_record_flips.csv'),
                 ['model', 'records_with_binary_check', 'records_whose_outcome_differs_between_runs', 'percent'] + [t for t, _ in BINARY], frow)

    taus = [fa.kendall_tau(fin[:, x], fin[:, y]) for x, y in itertools.combinations(range(R), 2)]
    S = ['# Repeated runs (%d runs of the same configuration)' % R, '', 'Runs: ' + ', '.join(a.runs), '',
         '| Model | ' + ' | '.join('Run %d' % (k + 1) for k in range(R)) + ' | Mean | SD | Range | Ranks | Run-1 bootstrap half-width |',
         '|---|' + '---|' * (R + 5)]
    for i, m in enumerate(M):
        S.append('| %s | ' % m + ' | '.join('%.2f' % v for v in fin[i]) + ' | %.2f | %.2f | %.2f | %s | %.2f |'
                 % (mean[i], sd[i], fin[i].max() - fin[i].min(), '/'.join(str(int(v)) for v in rank[i]), (hi1[i] - lo1[i]) / 2))
    S += ['', 'Sample SD across runs: %.2f to %.2f points (median %.2f); range %.2f to %.2f points.'
          % (sd.min(), sd.max(), np.median(sd), (fin.max(1) - fin.min(1)).min(), (fin.max(1) - fin.min(1)).max()),
          'Record-bootstrap half-width of run 1: %.2f to %.2f points.' % (((hi1 - lo1) / 2).min(), ((hi1 - lo1) / 2).max()),
          'Kendall tau between the rankings of pairs of runs: ' + ', '.join('%.3f' % x for x in taus) + '.',
          'Models whose rank differs between runs: ' + (', '.join(M[i] for i in range(len(M)) if len(set(rank[i])) > 1) or 'none') + '.',
          'Order by mean: ' + ' > '.join(M[i] for i in order) + '.', '',
          'Adjacent pairs by mean (difference of means; record-bootstrap interval of the run-averaged scores; runs won):']
    S += ['  %s vs %s: %s [%s, %s]; higher in %s runs' % (r[0], r[1], r[2], r[3], r[4], r[6]) for r in prow]
    S += ['', 'Mean between-run SD of task scores, by task: ' + ', '.join('%s %.2f' % (t, task_sd[t]) for t in D1.tasks) + '.',
          'Records whose binary correctness outcome differs between runs: ' + ', '.join('%s %s%%' % (r[0], r[3]) for r in frow) + '.',
          'Unscored records per run: ' + '; '.join('%s %s' % (M[i], '/'.join(map(str, uns[i]))) for i in range(len(M)) if uns[i].any()) + '.',
          'Responses stopped by the output limit per run: ' + '; '.join('%s %s' % (M[i], '/'.join(map(str, trn[i]))) for i in range(len(M)) if trn[i].any()) + '.']
    if a.low:
        DL, _, fl = load(a.low)
        S += ['', 'Score at the lower output limit against the runs at the higher limit:']
        lrow = []
        for i, m in enumerate(M):
            v = 100 * fl[DL.models.index(m)]
            z = (fin[i].min() - v)
            lrow.append([m, '%.2f' % v, '%.2f' % fin[i].min(), '%.2f' % fin[i].max(), '%.2f' % mean[i], '%.2f' % (mean[i] - v),
                         'below all runs' if v < fin[i].min() else ('within the range of the runs' if v <= fin[i].max() else 'above all runs')])
            S.append('  %s: %.2f vs runs %.2f to %.2f (mean %.2f, mean minus lower-limit score %.2f): %s' % (m, v, fin[i].min(), fin[i].max(), mean[i], mean[i] - v, lrow[-1][-1]))
        fa.write_csv(os.path.join(a.out, '23e_repeat_vs_lower_limit.csv'),
                     ['model', 'lower_limit_final_pct', 'min_of_runs', 'max_of_runs', 'mean_of_runs', 'mean_minus_lower_limit', 'position'], lrow)
    open(os.path.join(a.out, '23_repeat_summary.md'), 'w').write('\n'.join(S) + '\n')
    print('\n'.join(S))


if __name__ == '__main__':
    main()
