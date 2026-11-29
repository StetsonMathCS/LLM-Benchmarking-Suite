#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
facets_controls_table.py -- compare FACETS control submissions with the model runs.

Reads the model run directories (one sub-directory per model) and the control run
directories written by run_controls.py, and writes a comparison table (CSV +
LaTeX), a per-dimension table and one figure.

Usage:
    python3 facets_controls_table.py --models /path/to/reports/analysis \
        --controls /path/to/reports/controls --out /path/to/out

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
CORE = {'bug_fixing': 'functional_correctness', 'code_generation': 'reference_test_success',
        'refactoring': 'functional_correctness', 'translation': 'functional_correctness',
        'test_generation': 'generated_test_effectiveness', 'code_review': 'reference_review_similarity'}
CONTROL_LABEL = {'echo': 'Unchanged input', 'fixed_output': 'Prints expected output',
                 'generic_review': 'Generic review', 'reference': 'Reference answer'}
CONTROL_ORDER = ['echo', 'fixed_output', 'generic_review', 'reference']
CONTROL_SHORT = {'echo': 'Echo', 'fixed_output': 'Fixed output', 'generic_review': 'Generic review', 'reference': 'Reference'}


def read_run(path):
    recs = [json.loads(line) for line in open(os.path.join(path, 'results.jsonl'), encoding='utf-8') if line.strip()]
    man = json.load(open(os.path.join(path, 'manifest.json'), encoding='utf-8'))
    return recs, man


def task_stats(recs):
    """task -> dict(n, scored, errors, mean composite, core mean, per-dimension means)."""
    out = {}
    for t in TASKS:
        rs = [r for r in recs if r['task'] == t]
        if not rs:
            continue
        scored = [r for r in rs if r.get('combined_score') is not None]
        dims = {}
        for r in scored:
            for k, d in (r.get('details') or {}).items():
                if isinstance(d, dict):
                    ok = d.get('status') == 'ok' and d.get('score') is not None
                    dims.setdefault(k, []).append(float(d['score']) if ok else 0.0)
        out[t] = {
            'n': len(rs), 'scored': len(scored), 'errors': len(rs) - len(scored),
            'mean': float(np.mean([r['combined_score'] for r in scored])) if scored else float('nan'),
            'dims': {k: float(np.mean(v)) for k, v in dims.items()},
        }
        out[t]['core'] = out[t]['dims'].get(CORE[t], float('nan'))
    return out


def tex(s):
    return str(s).replace('_', r'\_').replace('%', r'\%')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--models', required=True)
    ap.add_argument('--controls', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    def out(name):
        return os.path.join(args.out, name)

    models, weights = {}, None
    for name in sorted(os.listdir(args.models)):
        p = os.path.join(args.models, name)
        if os.path.isdir(p) and os.path.exists(os.path.join(p, 'results.jsonl')):
            recs, man = read_run(p)
            models[name] = task_stats(recs)
            weights = weights or man['scoring_profile_definition']['task_weights']
    controls = {}
    for name in sorted(os.listdir(args.controls)):
        p = os.path.join(args.controls, name)
        if os.path.isdir(p) and os.path.exists(os.path.join(p, 'results.jsonl')):
            recs, man = read_run(p)
            controls[man.get('control') or name.replace('control-', '')] = task_stats(recs)
    order = [c for c in CONTROL_ORDER if c in controls] + [c for c in controls if c not in CONTROL_ORDER]
    names = sorted(models)
    wsum = float(sum(weights[t] for t in TASKS))

    def final(stats):
        if any(t not in stats for t in TASKS):
            return None
        return sum(weights[t] * stats[t]['mean'] for t in TASKS) / wsum

    model_final = {m: final(models[m]) for m in names}
    rows, lines, notes = [], [], []
    for t in TASKS:
        vals = np.array([models[m][t]['mean'] for m in names])
        row = {'task': t, 'model_min': vals.min(), 'model_mean': vals.mean(), 'model_max': vals.max()}
        for c in order:
            st = controls[c].get(t)
            row[c] = st['mean'] if st else None
            if st and c == 'echo':
                row['models_below_echo'] = int((vals < st['mean']).sum())
            if st and st['errors']:
                notes.append('%s, %s: %d of %d records ended in an evaluator error and are left out of the mean'
                             % (CONTROL_LABEL.get(c, c), LABEL[t], st['errors'], st['n']))
        rows.append(row)
    fvals = np.array([model_final[m] for m in names])
    frow = {'task': 'FINAL', 'model_min': fvals.min(), 'model_mean': fvals.mean(), 'model_max': fvals.max()}
    for c in order:
        f = final(controls[c])
        frow[c] = f
        if f is not None and c == 'echo':
            frow['models_below_echo'] = int((fvals < f).sum())
    rows.append(frow)

    hdr = ['task'] + order + ['model_min', 'model_mean', 'model_max', 'models_scoring_below_unchanged_input']

    def cell(v):
        return '' if v is None else '%.2f' % (100 * v)

    with open(out('16_controls_vs_models.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(hdr)
        for r in rows:
            w.writerow([r['task']] + [cell(r.get(c)) for c in order]
                       + [cell(r['model_min']), cell(r['model_mean']), cell(r['model_max']), r.get('models_below_echo', '')])

    def tcell(v):
        return '--' if v is None else '%.1f' % (100 * v)

    t = [r'\begin{table*}[t]', r'\centering', r'\small',
         r'\caption{Control submissions scored by the unmodified evaluator, against the range of the %d models. '
         r'Values are mean composite scores (\%%). No model is called for a control.}' % len(names),
         r'\label{tab:controls}',
         r'\begin{tabular}{l' + 'r' * len(order) + 'rrrr}', r'\toprule',
         ' & ' + r'\multicolumn{%d}{c}{Controls}' % len(order) + r' & \multicolumn{3}{c}{Models} & \\',
         r'\cmidrule(lr){2-%d} \cmidrule(lr){%d-%d}' % (1 + len(order), 2 + len(order), 4 + len(order)),
         'Task & ' + ' & '.join(CONTROL_SHORT.get(c, tex(c)) for c in order) + r' & Lowest & Mean & Highest & Below echo \\',
         r'\midrule']
    for r in rows:
        if r['task'] == 'FINAL':
            t.append(r'\midrule')
        name = 'Final score' if r['task'] == 'FINAL' else LABEL[r['task']]
        below = r.get('models_below_echo')
        t.append(' & '.join([name] + [tcell(r.get(c)) for c in order]
                            + [tcell(r['model_min']), tcell(r['model_mean']), tcell(r['model_max']),
                               '--' if below is None else '%d of %d' % (below, len(names))]) + r' \\')
    t += [r'\bottomrule', r'\end{tabular}']
    note = ('Echo: the task input returned unchanged as the answer. Fixed output: a program that only prints the '
            'stored expected output. Generic review: one fixed, content-free review. Reference: the dataset\'s own '
            'solution. Below echo: models whose task mean is lower than the echo control. A dash marks a task the '
            'control does not apply to.')
    if notes:
        note += ' ' + '; '.join(notes) + '.'
    t += [r'\par\vspace{2pt}{\footnotesize %s}' % note, r'\end{table*}']
    open(out('16_controls_vs_models.tex'), 'w').write('\n'.join(t) + '\n')

    with open(out('16b_controls_dimensions.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['control', 'task', 'records', 'records_scored', 'evaluator_errors', 'mean_composite',
                    'dimension', 'dimension_mean'])
        for c in order:
            for tname in TASKS:
                st = controls[c].get(tname)
                if not st:
                    continue
                for d, v in sorted(st['dims'].items()):
                    w.writerow([c, tname, st['n'], st['scored'], st['errors'], '%.4f' % st['mean'], d, '%.4f' % v])

    lines.append('# Control submissions against the %d models' % len(names))
    lines.append('')
    for r in rows:
        name = 'Final score' if r['task'] == 'FINAL' else LABEL[r['task']]
        parts = ['%s %s' % (CONTROL_LABEL.get(c, c), tcell(r.get(c))) for c in order if r.get(c) is not None]
        lines.append('- %-16s %s | models %s to %s (mean %s)%s' % (
            name, '; '.join(parts), tcell(r['model_min']), tcell(r['model_max']), tcell(r['model_mean']),
            '' if r.get('models_below_echo') is None else ' | models below unchanged input: %d of %d'
            % (r['models_below_echo'], len(names))))
    for c in order:
        for tname in TASKS:
            st = controls[c].get(tname)
            if st and tname != 'code_review':
                lines.append('- %s, %s: task-completion dimension mean %.3f' % (CONTROL_LABEL.get(c, c), LABEL[tname], st['core']))
    for n in notes:
        lines.append('- Note: ' + n)
    open(out('16_controls_summary.md'), 'w').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))

    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        print('matplotlib not available: figure skipped')
        return
    INK, INK2, GRID = '#0b0b0b', '#52514e', '#e3e2dd'
    BLUE, BLUE_LIGHT, ORANGE, AQUA = '#2a78d6', '#9ec5f4', '#eb6834', '#1baf7a'
    plt.rcParams.update({'font.size': 7.5, 'axes.edgecolor': INK2, 'axes.labelcolor': INK, 'xtick.color': INK2,
                         'ytick.color': INK, 'axes.linewidth': 0.6, 'pdf.fonttype': 42, 'font.family': 'DejaVu Sans'})
    fig, ax = plt.subplots(figsize=(7.0, 2.9))
    y = np.arange(len(rows))[::-1]
    for i, r in enumerate(rows):
        ax.hlines(y[i], 100 * r['model_min'], 100 * r['model_max'], color=BLUE_LIGHT, linewidth=7, zorder=1,
                  label='Models: lowest to highest' if i == 0 else None)
        ax.plot(100 * r['model_mean'], y[i], '|', color=BLUE, markersize=11, markeredgewidth=2.2, zorder=2,
                label='Models: mean' if i == 0 else None)
    style = {'echo': ('o', ORANGE, 6.5), 'fixed_output': ('^', AQUA, 7), 'generic_review': ('s', AQUA, 6),
             'reference': ('D', INK, 5)}
    seen = set()
    for i, r in enumerate(rows):
        for c in order:
            if r.get(c) is None:
                continue
            mk, col, ms = style.get(c, ('x', INK2, 6))
            ax.plot(100 * r[c], y[i], mk, color=col, markersize=ms, markeredgecolor='white', markeredgewidth=1.1, zorder=3,
                    label=CONTROL_LABEL.get(c, c) if c not in seen else None)
            seen.add(c)
    ax.set_yticks(y)
    ax.set_yticklabels(['Final score' if r['task'] == 'FINAL' else LABEL[r['task']] for r in rows])
    ax.axhline(0.5, color=GRID, linewidth=0.8)
    ax.set_xlim(0, 103)
    ax.set_xlabel('Mean composite score (%)')
    for s in ('top', 'right', 'left'):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis='y', length=0)
    ax.grid(axis='x', color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.legend(loc='center left', bbox_to_anchor=(1.01, 0.5), frameon=False, fontsize=7, handlelength=1.6)
    fig.savefig(out('fig_controls_vs_models.pdf'), bbox_inches='tight')
    fig.savefig(out('fig_controls_vs_models.png'), bbox_inches='tight', dpi=200)
    plt.close(fig)


if __name__ == '__main__':
    main()
