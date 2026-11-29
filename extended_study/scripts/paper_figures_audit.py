#!/usr/bin/env python3
"""paper_figures_audit.py -- the two audit figures of the manuscript as native TikZ/pgfplots code.

  fig4_repeats.tex      final scores of the repeated runs, with the run-1 record-bootstrap interval
  fig5_controls.tex     control submissions against the nine models, per task
  fig6_token_limit.tex  final score under the two output token limits

Reads the analysis outputs (no model or GPU needed):
  --main   folder with 04b_task_means_ci.csv and 16_controls_vs_models.csv
  --limit  folder with 18_before_after.csv
  --repeats  folder with 23_repeat_runs.csv (optional)
  --out    figure folder
"""
import argparse
import csv
import os

# same order as the tables and the heat map
TASKS = ['bug_fixing', 'code_generation', 'code_review', 'refactoring', 'test_generation', 'translation']
LABEL = {'code_generation': 'Code generation', 'bug_fixing': 'Bug fixing', 'refactoring': 'Refactoring',
         'translation': 'Translation', 'test_generation': 'Test generation', 'code_review': 'Code review',
         'FINAL': 'Final score'}


def num(x):
    x = (x or '').strip()
    return float(x.split('-')[0]) if x and x[0].isdigit() else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--main', required=True)
    ap.add_argument('--limit', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--repeats')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    # ------------------------------------------------------------------ data
    task_scores = {}
    for r in csv.DictReader(open(os.path.join(a.main, '04b_task_means_ci.csv'))):
        task_scores.setdefault(r['task'], []).append(float(r['task_mean_pct']))
    ctrl = {r['task']: r for r in csv.DictReader(open(os.path.join(a.main, '16_controls_vs_models.csv')))}
    lim = list(csv.DictReader(open(os.path.join(a.limit, '18_before_after.csv'))))
    finals = [num(r['after_final_pct']) for r in lim]
    task_scores['FINAL'] = finals

    # ------------------------------------------------------------------ figure 5: controls
    # Two lanes per row: the nine models below, the controls above, each control value beside its marker.
    # A control that scored above at least one model gets a dark outline and a bold value.
    rows = TASKS + ['FINAL']
    M0, C0, J = -3.0, 4.6, 1.9                                    # lane offsets and dot jitter, in pt
    L = ['%% Figure -- control submissions (no model) against the nine models, per task. One dot per model;',
         '%% the pale bar spans the lowest to the highest model. Values are task scores in percent.',
         r'\begin{tikzpicture}',
         r'\begin{axis}[facets axis, name=ax, width=4.88cm, height=6.18cm,',
         r'    xmin=0, xmax=100, ymin=0.45, ymax=7.55, y dir=reverse,',
         r'    xtick={0,20,40,60,80,100},',
         r'    ytick={1,...,7}, yticklabels={%s},' % ','.join(LABEL[t] for t in rows),
         r'    y tick style={draw=none}, y axis line style={draw=none},',
         r'    xmajorgrids, xlabel={Score (\%)}]',
         r'  \draw[facetsink!45, line width=0.3pt, densely dashed] (axis cs:0,6.5) -- (axis cs:100,6.5);']
    marks = {
        'echo': 'diamond, fill=facetsctrl, draw=%s, line width=%s, inner sep=1.5pt',
        'fixed_output': 'rectangle, fill=facetsctrl, draw=%s, line width=%s, inner sep=1.9pt',
        'generic_review': 'regular polygon, regular polygon sides=3, fill=facetsctrl, draw=%s, line width=%s, inner sep=1.15pt',
    }
    values = []
    for k, t in enumerate(rows, start=1):
        sc = sorted(task_scores[t])
        L.append('  %% %s: models (lower lane), controls (upper lane)' % LABEL[t])
        L.append(r'  \draw[facetsaccent!22, line width=6.6pt, line cap=round] ([yshift=%.1fpt]axis cs:%.2f,%d) -- ([yshift=%.1fpt]axis cs:%.2f,%d);'
                 % (M0, sc[0], k, M0, sc[-1], k))
        lanes = [[0.0, None], [J, None], [-J, None]]              # vertical offset in pt, last value placed
        for v in sc:
            free = [ln for ln in lanes if ln[1] is None or v - ln[1] >= 2.0]
            lane = free[0] if free else min(lanes, key=lambda ln: ln[1])
            lane[1] = v
            L.append(r'  \fill[facetsaccent, draw=white, line width=0.25pt] ([yshift=%.1fpt]axis cs:%.2f,%d) circle (1.35pt);'
                     % (M0 + lane[0], v, k))
        present = [(c, num(ctrl[t][c])) for c in ('echo', 'fixed_output', 'generic_review', 'reference')
                   if num(ctrl[t].get(c)) is not None]
        for c, v in present:
            beats = c != 'reference' and any(v > m for m in sc)
            if c == 'reference':
                L.append(r'  \node[circle, fill=white, draw=facetsink, line width=0.6pt, inner sep=1.45pt] at ([yshift=%.1fpt]axis cs:%.2f,%d) {};' % (C0, v, k))
            else:
                L.append(r'  \node[%s] at ([yshift=%.1fpt]axis cs:%.2f,%d) {};'
                         % (marks[c] % (('facetsink', '0.5pt') if beats else ('white', '0.3pt')), C0, v, k))
            # the value goes left of the marker; right of it for the reference answer, and for a marker
            # whose left side is taken by another control within 15 points
            right = c == 'reference' or any(o != c and 0 < v - ov < 15 for o, ov in present)
            L.append(r'  \node[font=%s, text=facetsink, anchor=%s, inner sep=0pt] at ([xshift=%s, yshift=%.1fpt]axis cs:%.2f,%d) {%.1f};'
                     % (r'\scriptsize\bfseries' if beats else r'\scriptsize', 'west' if right else 'east',
                        '4pt' if right else '-4pt', C0, v, k, v))
            values.append((LABEL[t], c, v))
    L += [r'\end{axis}',
          r'\node[anchor=south west, inner sep=0pt, font=\scriptsize, align=left] at ([xshift=-58pt, yshift=7pt]ax.north west) {%',
          r'  \tikz[baseline=-0.6ex]{\fill[facetsaccent] (0,0) circle (1.35pt);}\,model\quad',
          r'  \tikz[baseline=-0.6ex]{\fill[facetsctrl] (0,-2.6pt) -- (2.6pt,0) -- (0,2.6pt) -- (-2.6pt,0) -- cycle;}\,unchanged input\quad',
          r'  \tikz[baseline=-0.6ex]{\fill[facetsctrl] (-1.9pt,-1.9pt) rectangle (1.9pt,1.9pt);}\,hard-coded output\\[2pt]',
          r'  \tikz[baseline=-0.6ex]{\fill[facetsctrl] (-2.4pt,-1.7pt) -- (2.4pt,-1.7pt) -- (0,2.5pt) -- cycle;}\,generic review\quad',
          r'  \tikz[baseline=-0.6ex]{\draw[facetsink, line width=0.6pt] (0,0) circle (1.9pt);}\,reference answer\quad',
          r'  \tikz[baseline=-0.6ex]{\draw[facetsaccent!22, line width=6.6pt, line cap=round] (0,0) -- (8pt,0);}\,range of the nine models\\[2pt]',
          r'  \textbf{bold value}: control that scored above at least one model};',
          r'\end{tikzpicture}%']
    open(os.path.join(a.out, 'fig5_controls.tex'), 'w').write('\n'.join(L) + '\n')

    # ------------------------------------------------------------------ figure 6: output token limit
    order = sorted(lim, key=lambda r: -num(r['after_final_pct']))
    names = [r['model'] for r in order]
    L = ['%% Figure -- final score under the 4,096- and 16,384-token output limits (all other settings equal),',
         '%% with the 4,096-token score and the number of responses stopped by the limit under each.',
         r'\begin{tikzpicture}',
         r'\begin{axis}[facets axis, name=ax, width=3.15cm, height=5.3cm,',
         r'    xmin=50, xmax=90, ymin=0.4, ymax=%d.6, y dir=reverse,' % len(names),
         r'    xtick={50,60,70,80,90},',
         r'    ytick={1,...,%d}, yticklabels={%s},' % (len(names), ','.join(names)),
         r'    y tick style={draw=none}, y axis line style={draw=none},',
         r'    xmajorgrids, xlabel={Final score (\%)}]']
    for k, r in enumerate(order, start=1):
        b, f = num(r['before_final_pct']), num(r['after_final_pct'])
        lower_after = '-' in r['after_final_pct'] and int(r['after_not_scored']) > 1      # incomplete run
        killed_before = '-' in r['before_final_pct']
        L.append(r'  \draw[facetsink!55, line width=0.6pt] (axis cs:%.2f,%d) -- (axis cs:%.2f,%d);' % (b, k, f, k))
        L.append(r'  \node[circle, fill=white, draw=facetsaccent, line width=0.7pt, inner sep=1.5pt] at (axis cs:%.2f,%d) {};' % (b, k))
        L.append(r'  \node[circle, fill=facetsaccent, draw=white, line width=0.3pt, inner sep=1.85pt] at (axis cs:%.2f,%d) {};' % (f, k))
        if abs(f - b) > 10:
            L.append(r'  \node[font=\scriptsize, text=facetsink, anchor=south, inner sep=1.6pt] at (axis cs:%.2f,%d) {$+$%.2f};'
                     % ((b + f) / 2, k, f - b))
        if lower_after:
            L.append(r'  \node[font=\scriptsize, anchor=south west, inner sep=0.5pt] at (axis cs:%.2f,%d) {$\dagger$};' % (f + 0.6, k))
        L.append(r'  \node[font=\scriptsize, anchor=east, inner sep=0pt] at ([xshift=30pt]axis cs:90,%d) {%.2f%s};'
                 % (k, b, r'\rlap{$^{\ddagger}$}' if killed_before else ''))
        L.append(r'  \node[font=\scriptsize, anchor=east, inner sep=0pt] at ([xshift=46pt]axis cs:90,%d) {%s};' % (k, r['before_hit_limit']))
        L.append(r'  \node[font=\scriptsize, anchor=center, inner sep=0pt] at ([xshift=52pt]axis cs:90,%d) {$\rightarrow$};' % k)
        L.append(r'  \node[font=\scriptsize, anchor=east, inner sep=0pt] at ([xshift=64pt]axis cs:90,%d) {%s};' % (k, r['after_hit_limit']))
    L += [r'  \node[font=\scriptsize, anchor=south east, inner sep=0pt, align=right] at ([xshift=30pt, yshift=5pt]axis cs:90,0.4) {score at\\[-1pt]4,096};',
          r'  \node[font=\scriptsize, anchor=south, inner sep=0pt, align=center] at ([xshift=51pt, yshift=5pt]axis cs:90,0.4) {stopped\\[-1pt]responses};',
          r'\end{axis}',
          r'\node[anchor=south west, inner sep=0pt, font=\scriptsize] at ([xshift=-72pt, yshift=20pt]ax.north west) {%',
          r'  \tikz[baseline=-0.6ex]{\draw[facetsaccent, line width=0.7pt] (0,0) circle (1.9pt);}\,4,096-token limit\quad',
          r'  \tikz[baseline=-0.6ex]{\fill[facetsaccent] (0,0) circle (2.2pt);}\,16,384-token limit};',
          r'\end{tikzpicture}%']
    open(os.path.join(a.out, 'fig6_token_limit.tex'), 'w').write('\n'.join(L) + '\n')

    # ------------------------------------------------------------------ figure 4: repeated runs
    if a.repeats:
        rr = list(csv.DictReader(open(os.path.join(a.repeats, '23_repeat_runs.csv'))))
        nrun = len([k for k in rr[0] if k.endswith('_final_pct') and k.startswith('run')])
        off = {1: [0.0], 2: [2.6, -2.6], 3: [3.1, 0.0, -3.1]}.get(nrun, [0.0] * nrun)   # run 1 on top
        # run 1 is a filled dot and the later runs are hollow, because the grey bar is the interval of run 1;
        # a model with unscored records in every run is a lower bound and carries a dagger
        def label(r):
            lower = all(int(float(r.get('run%d_unscored' % (j + 1)) or 0)) > 0 for j in range(nrun))
            return (r'{%s\rlap{$^{\dagger}$}}' % r['model']) if lower else r['model']
        later = 'runs 2 and 3' if nrun == 3 else ('run 2' if nrun == 2 else 'runs 2 to %d' % nrun)
        L = ['%% Figure -- final scores of the repeated runs (run 1 filled, %s hollow; top to bottom) and their mean (tick),' % later,
             '%% over the record-level bootstrap 95% interval of run 1 (grey bar).',
             r'\begin{tikzpicture}',
             r'\begin{axis}[facets axis, name=ax, width=5.2cm, height=6.3cm,',
             r'    xmin=52, xmax=92, ymin=0.4, ymax=%d.6, y dir=reverse,' % len(rr),
             r'    xtick={55,60,65,70,75,80,85,90},',
             r'    ytick={1,...,%d}, yticklabels={%s},' % (len(rr), ','.join(label(r) for r in rr)),
             r'    y tick style={draw=none}, y axis line style={draw=none},',
             r'    xmajorgrids, xlabel={Final score (\%)}]']
        for k, r in enumerate(rr, start=1):
            L.append(r'  \draw[facetsink!16, line width=9.4pt] (axis cs:%s,%d) -- (axis cs:%s,%d);' % (r['run1_boot_ci95_low'], k, r['run1_boot_ci95_high'], k))
            L.append(r'  \draw[facetsink!80, line width=0.45pt] ([yshift=-5.6pt]axis cs:%s,%d) -- ([yshift=5.6pt]axis cs:%s,%d);' % (r['mean_pct'], k, r['mean_pct'], k))
            for j in range(nrun):
                if j == 0:
                    L.append(r'  \fill[facetsaccent, draw=white, line width=0.25pt] ([yshift=%.1fpt]axis cs:%s,%d) circle (1.45pt);'
                             % (off[j], r['run%d_final_pct' % (j + 1)], k))
                else:
                    L.append(r'  \draw[facetsaccent, fill=white, line width=0.5pt] ([yshift=%.1fpt]axis cs:%s,%d) circle (1.25pt);'
                             % (off[j], r['run%d_final_pct' % (j + 1)], k))
        L += [r'\end{axis}',
              r'\node[anchor=south west, inner sep=0pt, font=\scriptsize, align=left] at ([xshift=-72pt, yshift=7pt]ax.north west) {%',
              r'  \tikz[baseline=-0.6ex]{\fill[facetsaccent] (0,0) circle (1.45pt);}\,run 1\quad',
              r'  \tikz[baseline=-0.6ex]{\draw[facetsaccent, fill=white, line width=0.5pt] (0,0) circle (1.25pt);}\,%s\quad' % later,
              r'  \tikz[baseline=-0.6ex]{\draw[facetsink!80, line width=0.45pt] (0,-3.4pt) -- (0,3.4pt);}\,mean of the runs\quad',
              r'  $^{\dagger}$\,lower bound (Table~\ref{tab:repeats})\\[2pt]',
              r'  \tikz[baseline=-0.6ex]{\draw[facetsink!16, line width=6.4pt] (0,0) -- (10pt,0);}\,record-level bootstrap 95\% interval of run 1};',
              r'\end{tikzpicture}%']
        open(os.path.join(a.out, 'fig4_repeats.tex'), 'w').write('\n'.join(L) + '\n')

    with open(os.path.join(a.out, 'figure_values_audit.txt'), 'w') as f:
        f.write('fig5_controls: control values plotted\n')
        for t, c, v in values:
            f.write('  %-16s %-15s %.2f\n' % (t, c, v))
        f.write('fig6_token_limit: model, 4,096 score, 16,384 score, stopped at 4,096, stopped at 16,384\n')
        for r in order:
            f.write('  %-24s %s %s %s %s\n' % (r['model'], r['before_final_pct'], r['after_final_pct'],
                                              r['before_hit_limit'], r['after_hit_limit']))
    print('wrote fig5_controls.tex, fig6_token_limit.tex, figure_values_audit.txt')


if __name__ == '__main__':
    main()
