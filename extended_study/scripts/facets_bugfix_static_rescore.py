#!/usr/bin/env python3
"""Re-score the two bug-fixing static checks with the original program supplied.

In the audited runs the linting and vulnerabilities checks received no original program on bug
fixing, so every output that produced code scored 1.0 on both. The stored results still hold the
finding counts for each output, and the unchanged-input control (the buggy program submitted as
its own repair) holds the counts for each original program. This script applies the evaluator's
own comparison formulas to those stored counts. Nothing is executed and no analyzer is run.

    python3 facets_bugfix_static_rescore.py --runs RUN1 [RUN2 RUN3] --controls CONTROLS --out OUT

Outputs: 25_bugfix_static_rescore.md, 25a_bugfix_static_by_model.csv, 25b_bugfix_static_records.csv
"""
import argparse
import copy
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facets_analysis as fa  # noqa: E402

TASK = 'bug_fixing'
NOTE = 'No original code provided for comparison'
ECHO = 'control-echo'


def lint_score(orig, gen):
    """LintingDimension._calculate_score in the audited implementation."""
    if orig == 0 and gen == 0:
        return 1.0
    if gen > orig:
        return max(0.0, 1.0 - (gen - orig) / max(orig, 1))
    return 1.0


def vuln_score(orig, gen):
    """VulnerabilitiesDimension._calculate_score in the audited implementation."""
    if orig == 0 and gen == 0:
        return 1.0
    if gen > orig:
        return max(0.0, 1.0 - ((gen - orig) / max(gen, 1)))
    return 1.0


CHECKS = (('linting', 'generated_violations', lint_score), ('vulnerabilities', 'generated_vulnerabilities', vuln_score))


def count_of(rec, dim, key):
    """Stored finding count of one output, or None when the check did not run without an original."""
    d = (rec.get('details') or {}).get(dim)
    if not isinstance(d, dict) or d.get('status') != 'ok':
        return None
    det = d.get('details') or {}
    if det.get('note') != NOTE or det.get(key) is None:
        return None
    return int(det[key])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--runs', nargs='+', required=True)
    ap.add_argument('--controls', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--bootstrap', type=int, default=10000)
    ap.add_argument('--seed', type=int, default=20261111)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    ctrl = fa.load_runs(a.controls)
    if ECHO not in ctrl:
        sys.exit('no %s under %s' % (ECHO, a.controls))
    orig = {}
    for (t, rid), r in ctrl[ECHO]['records'].items():
        if t != TASK:
            continue
        orig[rid] = tuple(count_of(r, dim, key) for dim, key, _f in CHECKS)
    bad = [rid for rid, c in orig.items() if None in c]
    if bad:
        sys.exit('unchanged-input control has no stored count for records %s' % ', '.join(sorted(bad)))

    md = ['# Bug-fixing static checks re-scored with the original program supplied', '',
          'Counts come from the stored results. The count for each original program is the count stored for the',
          'unchanged-input control. The comparison formulas are those of the audited implementation.', '',
          'Original programs: %d. With a pylint count above zero: %d (counts %s). With a bandit count above zero: %d.'
          % (len(orig), sum(1 for c in orig.values() if c[0] > 0),
             ', '.join(str(c[0]) for _r, c in sorted(orig.items(), key=lambda kv: fa.rid_key(kv[0])) if c[0] > 0) or 'none',
             sum(1 for c in orig.values() if c[1] > 0)), '']
    by_model, by_record = [], []
    rng = np.random.default_rng(a.seed)
    worst = 0.0
    for k, root in enumerate(a.runs, 1):
        D = fa.build(fa.load_runs(root))
        if set(D.ids[TASK]) != set(orig):
            sys.exit('run %s and the control do not hold the same bug-fixing records' % root)
        D2 = copy.copy(D)
        D2.dim = {t: {d: v.copy() for d, v in dims.items()} for t, dims in D.dim.items()}
        stats = {m: {'lint_scored': 0, 'lint_with_findings': 0, 'lint_below_1': 0, 'vuln_scored': 0,
                     'vuln_with_findings': 0, 'vuln_below_1': 0} for m in D.models}
        for i, m in enumerate(D.models):
            for j, rid in enumerate(D.ids[TASK]):
                r = D.runs[m]['records'][(TASK, rid)]
                for c, (dim, key, f) in enumerate(CHECKS):
                    gen = count_of(r, dim, key)
                    if gen is None:
                        continue  # no code was produced or the check failed: the stored score stands
                    new = f(orig[rid][c], gen)
                    old = D.dim[TASK][dim][i, j]
                    D2.dim[TASK][dim][i, j] = new
                    tag = 'lint' if dim == 'linting' else 'vuln'
                    stats[m][tag + '_scored'] += 1
                    stats[m][tag + '_with_findings'] += int(gen > 0)
                    stats[m][tag + '_below_1'] += int(new < 1.0)
                    if new != old:
                        by_record.append([k, m, rid, dim, orig[rid][c], gen, '%.4f' % old, '%.4f' % new])
        c0, c1 = fa.composites(D), fa.composites(D2)
        f0, f1 = 100 * fa.final_scores(D, c0), 100 * fa.final_scores(D2, c1)
        t0, t1 = 100 * c0[TASK].mean(axis=1), 100 * c1[TASK].mean(axis=1)
        r0, r1 = fa.ranks_of(f0), fa.ranks_of(f1)
        md += ['## Run %d (%s)' % (k, root), '',
               '| model | outputs scored | lint: with findings | lint: below 1 | vuln: with findings | vuln: below 1 | bug fixing before | after | final before | after | change | rank before | after |',
               '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
        for i, m in enumerate(D.models):
            s = stats[m]
            md.append('| %s | %d | %d | %d | %d | %d | %.2f | %.2f | %.2f | %.2f | %+.3f | %d | %d |'
                      % (m, s['lint_scored'], s['lint_with_findings'], s['lint_below_1'], s['vuln_with_findings'],
                         s['vuln_below_1'], t0[i], t1[i], f0[i], f1[i], f1[i] - f0[i], r0[i], r1[i]))
            by_model.append([k, m, s['lint_scored'], s['lint_with_findings'], s['lint_below_1'], s['vuln_scored'],
                             s['vuln_with_findings'], s['vuln_below_1'], '%.4f' % t0[i], '%.4f' % t1[i],
                             '%.4f' % f0[i], '%.4f' % f1[i], '%.4f' % (f1[i] - f0[i]), r0[i], r1[i]])
        worst = max(worst, float(np.max(np.abs(f1 - f0))))
        tot = {key: sum(stats[m][key] for m in D.models) for key in stats[D.models[0]]}
        md += ['', 'Outputs scored: %d. Lint: %d with a count above zero, %d scored below 1 once the original is supplied. '
               'Vulnerabilities: %d with a count above zero, %d below 1.'
               % (tot['lint_scored'], tot['lint_with_findings'], tot['lint_below_1'], tot['vuln_with_findings'],
                  tot['vuln_below_1']),
               'Largest change in a final score: %.3f points. Ranks changed: %s.'
               % (float(np.max(np.abs(f1 - f0))), 'no' if list(r0) == list(r1) else 'yes')]
        if a.bootstrap:
            overlap, _note = fa.humaneval_overlap(D)
            fin, _ = fa.bootstrap(D, {'stored': c0, 'rescored': c1}, a.bootstrap, rng, overlap)
            md += ['', '| adjacent pair | stored gap [95% interval] | re-scored gap [95% interval] |', '|---|---|---|']
            order = np.argsort(-f0, kind='stable')
            for x, y in zip(order[:-1], order[1:]):
                cells = []
                for name, f in (('stored', f0), ('rescored', f1)):
                    d = 100 * (fin[name][x] - fin[name][y])
                    cells.append('%.2f [%.2f, %.2f]' % (f[x] - f[y], np.percentile(d, 2.5), np.percentile(d, 97.5)))
                md.append('| %s over %s | %s | %s |' % (D.models[x], D.models[y], cells[0], cells[1]))
        md.append('')
    md += ['Largest change in any final score across the runs: %.3f points.' % worst, '']
    with open(os.path.join(a.out, '25_bugfix_static_rescore.md'), 'w') as f:
        f.write('\n'.join(md))
    fa.write_csv(os.path.join(a.out, '25a_bugfix_static_by_model.csv'),
                 ['run', 'model', 'lint_scored', 'lint_with_findings', 'lint_below_1', 'vuln_scored', 'vuln_with_findings',
                  'vuln_below_1', 'bug_fixing_before', 'bug_fixing_after', 'final_before', 'final_after', 'change',
                  'rank_before', 'rank_after'], by_model)
    fa.write_csv(os.path.join(a.out, '25b_bugfix_static_records.csv'),
                 ['run', 'model', 'record_id', 'dimension', 'original_count', 'output_count', 'stored_score', 'rescored'],
                 by_record)
    print('\n'.join(md))


if __name__ == '__main__':
    main()
