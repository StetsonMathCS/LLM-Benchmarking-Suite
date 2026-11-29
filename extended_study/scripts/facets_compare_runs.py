#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
facets_compare_runs.py -- compare two sets of FACETS runs model by model
(for example the original study against a rerun with a larger token limit).

Usage:
    python3 facets_compare_runs.py --before /path/to/reports/analysis \
        --after /path/to/reports/runs_tok16384 --out /path/to/out \
        --before-label "4,096-token limit" --after-label "16,384-token limit"

Requires Python >= 3.8 and numpy. matplotlib is optional.
"""
import argparse
import csv
import json
import os

import numpy as np

TASKS = ['code_generation', 'bug_fixing', 'refactoring', 'translation', 'test_generation', 'code_review']
LABEL = {'code_generation': 'Code generation', 'bug_fixing': 'Bug fixing', 'refactoring': 'Refactoring',
         'translation': 'Translation', 'test_generation': 'Test generation', 'code_review': 'Code review'}


def dim_score(d):
    if not isinstance(d, dict) or d.get('score') is None or d.get('status') != 'ok':
        return 0.0
    return float(d['score'])


def load(root):
    runs = {}
    for name in sorted(os.listdir(root)):
        p = os.path.join(root, name)
        if not (os.path.isdir(p) and os.path.exists(os.path.join(p, 'results.jsonl'))):
            continue
        recs = [json.loads(line) for line in open(os.path.join(p, 'results.jsonl'), encoding='utf-8') if line.strip()]
        man = json.load(open(os.path.join(p, 'manifest.json'), encoding='utf-8'))
        runs[name] = (recs, man)
    return runs


def summarise(recs, man, planned):
    prof = man['scoring_profile_definition']
    tw, dw = prof['task_weights'], prof['dimension_weights']
    by = {t: {} for t in TASKS}
    for r in recs:
        if r['task'] in by:
            by[r['task']][str(r['record_id'])] = r
    lower, upper, task_mean = 0.0, 0.0, {}
    unscored = trunc = empty = 0
    for t in TASKS:
        lo, hi = [], []
        for rid in planned[t]:
            r = by[t].get(rid)
            if r is None:
                lo.append(0.0)
                hi.append(1.0)
                unscored += 1
                continue
            det = r.get('details') or {}
            comp = sum(dw[t][d] * dim_score(det.get(d)) for d in dw[t])
            is_err = r.get('status') == 'error'
            unscored += is_err
            lo.append(comp)
            hi.append(1.0 if is_err else comp)
            trunc += (r.get('response_stop_reason') == 'length')
            empty += isinstance(det.get('candidate_failure'), str)
        task_mean[t] = float(np.mean(lo))
        lower += tw[t] * float(np.mean(lo))
        upper += tw[t] * float(np.mean(hi))
    tot = float(sum(tw[t] for t in TASKS))
    req = man.get('requested_generation_settings') or {}
    return {'lower': lower / tot, 'upper': upper / tot, 'task': task_mean, 'unscored': int(unscored),
            'hit_limit': int(trunc), 'empty': int(empty), 'max_tokens': req.get('max_tokens'),
            'official': json.dumps(man.get('status'))}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--before', required=True)
    ap.add_argument('--after', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--before-label', default='Before')
    ap.add_argument('--after-label', default='After')
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    def out(name):
        return os.path.join(args.out, name)

    before, after = load(args.before), load(args.after)
    planned = {t: sorted({str(r['record_id']) for recs, _ in list(before.values()) + list(after.values())
                          for r in recs if r['task'] == t}, key=lambda x: int(x) if x.isdigit() else x) for t in TASKS}
    B = {m: summarise(recs, man, planned) for m, (recs, man) in before.items()}
    A = {m: summarise(recs, man, planned) for m, (recs, man) in after.items()}
    names = sorted(set(B) | set(A), key=lambda m: -(A[m]['lower'] if m in A else B[m]['lower']))

    def rng(s):
        if s is None:
            return ''
        if s['unscored']:
            return '%.2f-%.2f' % (100 * s['lower'], 100 * s['upper'])
        return '%.2f' % (100 * s['lower'])

    rows = []
    for m in names:
        b, a = B.get(m), A.get(m)
        delta = '' if (a is None or b is None) else '%+.2f' % (100 * (a['lower'] - b['lower']))
        rows.append([m, rng(b), b['hit_limit'] if b else '', b['empty'] if b else '',
                     rng(a), a['hit_limit'] if a else '', a['empty'] if a else '', a['unscored'] if a else '', delta])
    with open(out('18_before_after.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['model', 'before_final_pct', 'before_hit_limit', 'before_empty', 'after_final_pct', 'after_hit_limit',
                    'after_empty', 'after_not_scored', 'change_points'])
        w.writerows(rows)
    with open(out('18b_before_after_by_task.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['model', 'task', 'before_task_mean_pct', 'after_task_mean_pct', 'change_points'])
        for m in names:
            for t in TASKS:
                b = B[m]['task'][t] if m in B else None
                a = A[m]['task'][t] if m in A else None
                w.writerow([m, t, '' if b is None else '%.2f' % (100 * b), '' if a is None else '%.2f' % (100 * a),
                            '' if (a is None or b is None) else '%+.2f' % (100 * (a - b))])

    def tx(s):
        return str(s).replace('_', r'\_').replace('%', r'\%').replace('-', '--') if s != '' else '--'

    lines = [r'\begin{table*}[t]', r'\centering', r'\small',
             r'\caption{Final composite score (\%) per model under the two run conditions. Hit limit: responses stopped '
             r'by the token limit. Empty: responses with no answer text.}',
             r'\label{tab:beforeafter}', r'\begin{tabular}{lrrrrrrr}', r'\toprule',
             r' & \multicolumn{3}{c}{%s} & \multicolumn{3}{c}{%s} & \\' % (args.before_label.replace('%', r'\%'), args.after_label.replace('%', r'\%')),
             r'\cmidrule(lr){2-4} \cmidrule(lr){5-7}',
             r'Model & Final & Hit limit & Empty & Final & Hit limit & Empty & Change \\', r'\midrule']
    for r in rows:
        lines.append(' & '.join([r[0].replace('_', r'\_'), tx(r[1]), str(r[2]) if r[2] != '' else '--',
                                 str(r[3]) if r[3] != '' else '--', tx(r[4]), str(r[5]) if r[5] != '' else '--',
                                 str(r[6]) if r[6] != '' else '--',
                                 (r[8].replace('-', '$-$').replace('+', '$+$')) if r[8] else '--']) + r' \\')
    notes = ['A range is given where records could not be scored; its ends count those records as zero and as full marks.']
    for m in names:
        if m in A and A[m]['unscored']:
            notes.append('%s: %d record(s) not scored.' % (m.replace('_', r'\_'), A[m]['unscored']))
        if m not in A:
            notes.append('%s was not rerun.' % m.replace('_', r'\_'))
    lines += [r'\bottomrule', r'\end{tabular}', r'\par\vspace{2pt}{\footnotesize %s}' % ' '.join(notes), r'\end{table*}']
    open(out('18_before_after.tex'), 'w').write('\n'.join(lines) + '\n')

    S = ['# %s  versus  %s' % (args.before_label, args.after_label), '']
    for r in rows:
        S.append('- %-24s before %-12s (hit limit %s, empty %s) | after %-12s (hit limit %s, empty %s, not scored %s) | change %s'
                 % (r[0], r[1] or 'n/a', r[2], r[3], r[4] or 'not rerun', r[5], r[6], r[7], r[8] or 'n/a'))
    common = [m for m in names if m in A and m in B]
    stable = [m for m in common if B[m]['hit_limit'] <= 3]
    if stable:
        d = [100 * (A[m]['lower'] - B[m]['lower']) for m in stable]
        S += ['', 'Models that hit the limit on 3 or fewer records before (%s): mean absolute change %.2f points, largest %.2f.'
              % (', '.join(stable), float(np.mean(np.abs(d))), float(np.max(np.abs(d))))]
    open(out('18_before_after_summary.md'), 'w').write('\n'.join(S) + '\n')
    print('\n'.join(S))

    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        return
    INK, INK2, GRID, BLUE, BLUE_LIGHT = '#0b0b0b', '#52514e', '#e3e2dd', '#184f95', '#9ec5f4'
    plt.rcParams.update({'font.size': 7.5, 'axes.edgecolor': INK2, 'axes.labelcolor': INK, 'xtick.color': INK2,
                         'ytick.color': INK, 'axes.linewidth': 0.6, 'pdf.fonttype': 42, 'font.family': 'DejaVu Sans'})
    fig, ax = plt.subplots(figsize=(3.4, 2.7))
    y = np.arange(len(names))[::-1]
    seen = set()
    for i, m in enumerate(names):
        b, a = B.get(m), A.get(m)
        if a is not None and b is not None:
            ax.plot([100 * b['lower'], 100 * a['lower']], [y[i], y[i]], color=GRID, linewidth=2.2, zorder=1)
        if b is not None:
            ax.plot(100 * b['lower'], y[i], 'o', color=BLUE_LIGHT, markersize=6.5, markeredgecolor='white',
                    markeredgewidth=1.1, zorder=2, label=None if 'b' in seen else args.before_label)
            seen.add('b')
        if a is not None:
            if a['unscored']:
                ax.plot([100 * a['lower'], 100 * a['upper']], [y[i], y[i]], color=BLUE, linewidth=2.2, zorder=2)
            ax.plot(100 * a['lower'], y[i], 'o', color=BLUE, markersize=6.5, markeredgecolor='white', markeredgewidth=1.1,
                    zorder=3, label=None if 'a' in seen else args.after_label)
            seen.add('a')
            ax.text(101.5, y[i], '%.1f' % (100 * a['lower']), va='center', ha='left', fontsize=7.5, color=INK)
        else:
            ax.text(101.5, y[i], 'not rerun', va='center', ha='left', fontsize=6.8, color=INK2)
    ax.set_yticks(y)
    ax.set_yticklabels(names)
    ax.set_xlim(40, 100)
    ax.set_xlabel('Final composite score (%)')
    for s in ('top', 'right', 'left'):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis='y', length=0)
    ax.grid(axis='x', color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.legend(loc='upper center', bbox_to_anchor=(0.4, -0.2), frameon=False, fontsize=7, ncol=1, handlelength=1.2)
    fig.savefig(out('fig_before_after.pdf'), bbox_inches='tight')
    fig.savefig(out('fig_before_after.png'), bbox_inches='tight', dpi=200)
    plt.close(fig)


if __name__ == '__main__':
    main()
