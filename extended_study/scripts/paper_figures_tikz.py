#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
paper_figures_tikz.py -- write the manuscript's figures as native TikZ/pgfplots code.

The figures are typeset by LaTeX inside the paper, so their fonts, sizes and line
weights match the body text. Each figure is one file under --out:

    facets_figstyle.tex   shared colours and axis style (\\input once in the preamble)
    fig1_pipeline.tex     evaluation of one record (static diagram)
    fig2_radar.tex        per-task profile of each model (small multiples)
    fig3_heatmap.tex      mean task score per model (shaded table)
    fig4_violin.tex       distribution of record scores per model
    fig5_score_vs_size.tex  final score against parameter count
    fig6_task_means.tex   mean task score across models

Usage:
    python3 paper_figures_tikz.py --runs runs_tok16384 --out paper_revised/figures
"""
import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facets_analysis as fa  # noqa: E402

TASKS = ['bug_fixing', 'code_generation', 'code_review', 'refactoring', 'test_generation', 'translation']
LABEL = {'bug_fixing': 'Bug Fixing', 'code_generation': 'Code Generation', 'code_review': 'Code Review',
         'refactoring': 'Refactoring', 'test_generation': 'Test Generation', 'translation': 'Translation'}
ABBR = {'bug_fixing': 'BF', 'code_generation': 'CG', 'code_review': 'CR', 'refactoring': 'RF',
        'test_generation': 'TG', 'translation': 'TR'}
HEAD2 = {'bug_fixing': r'Bug\strut\\fixing\strut', 'code_generation': r'Code\strut\\gen.\strut',
         'code_review': r'Code\strut\\review\strut', 'refactoring': r'Refac-\strut\\toring\strut',
         'test_generation': r'Test\strut\\gen.\strut', 'translation': r'Trans-\strut\\lation\strut'}
# total parameters in billions, as listed in the manuscript's model table
PARAMS = {'qwen3.8': 27, 'gpt-oss': 20, 'gemma4': 31, 'llama3': 70, 'ministral-3': 3, 'phi4-mini': 3.8,
          'nemotron-3.5-lightning': 30, 'qwen3.6': 35, 'mistral': 7}

STYLE = r"""%% Shared style for the FACETS figures. Requires tikz and pgfplots.
\definecolor{facetsaccent}{HTML}{1F5A94}
\definecolor{facetsink}{HTML}{1A1A1A}
\definecolor{facetsgray}{HTML}{6E6E6E}
\definecolor{facetsgrid}{HTML}{DCDCDC}
\definecolor{facetsred}{HTML}{B5403A}
\definecolor{facetsctrl}{HTML}{D55E00}% control markers in the controls figure (lighter than the blue in grayscale)
\pgfplotsset{
  facets axis/.style={
    scale only axis,
    axis line style={draw=facetsink!75, line width=0.4pt},
    axis x line*=bottom,
    axis y line*=left,
    tick style={draw=facetsink!75, line width=0.4pt},
    tick align=outside,
    major tick length=2pt,
    grid style={draw=facetsgrid, line width=0.3pt},
    tick label style={font=\footnotesize},
    label style={font=\footnotesize},
    clip=false,
  },
}
"""

FIG1 = r"""%% Figure 1 -- evaluation of one record (static diagram).
\begin{tikzpicture}[
    font=\footnotesize,
    >={Stealth[length=4.5pt,width=3.5pt]},
    line width=0.4pt,
    box/.style={draw=facetsink!75, rounded corners=1.5pt, align=center, inner sep=3pt, minimum height=8.5mm},
    stage/.style={box, fill=facetsaccent!9, minimum width=28mm},
    task/.style={draw=facetsink!55, rounded corners=1.5pt, fill=black!4, align=left, inner sep=3pt,
                 text width=48mm, minimum height=10.5mm},
    ev/.style={draw=facetsink!55, rounded corners=1.5pt, fill=white, align=left, inner sep=3pt,
               text width=33mm, minimum height=8.5mm, font={\scriptsize\hyphenpenalty=10000\exhyphenpenalty=10000}},
    status/.style={draw=facetsred!80!black, rounded corners=1.5pt, align=left, inner sep=3pt, fill=facetsred!8},
    agg/.style={box, fill=facetsaccent!9, minimum width=30mm}
    ]
  % stage row
  \node[stage] (rec)  at (1.5,0)  {\textbf{Record}\\[-1pt]{\scriptsize dataset row}};
  \node[stage] (pro)  at (5.0,0)  {\textbf{Prompt}\\[-1pt]{\scriptsize template, placeholders}};
  \node[stage] (prov) at (8.5,0)  {\textbf{Provider}\\[-1pt]{\scriptsize unified call}};
  \node[stage] (resp) at (12.0,0) {\textbf{Response}\\[-1pt]{\scriptsize\ttfamily LLMResponse}};
  \node[stage] (art)  at (15.5,0) {\textbf{Artifact}\\[-1pt]{\scriptsize code, review, or suite}};
  \draw[->] (rec) -- (pro);
  \draw[->] (pro) -- (prov);
  \draw[->] (prov) -- (resp);
  \draw[->] (resp) -- (art);
  % task dispatch
  \node[box, fill=facetsaccent!20, text width=68mm] (disp) at (8.5,-1.45)
    {\textbf{Task dispatch}\\[-1pt]{\scriptsize the record's task fixes its dimension set and its weights;\\[-1pt]
     exactly one of the six sets below applies to a given record}};
  \draw[->] (art.south) -- ++(0,-0.25) -| (disp.north);
  % task boxes: task weight after the name, then dimension weights and evidence class
  \node[task] (cg) at (2.9,-3.05)  {\textbf{Code generation} {\scriptsize weight 0.27}\\[-1pt]
      {\scriptsize CC .40 (D)\quad RTS .60 (A)}};
  \node[task] (tg) at (8.5,-3.05)  {\textbf{Test generation} {\scriptsize weight 0.12}\\[-1pt]
      {\scriptsize CC .25 (D)\quad GTE .75 (A)}};
  \node[task] (cr) at (14.1,-3.05) {\textbf{Code review} {\scriptsize weight 0.15}\\[-1pt]
      {\scriptsize RRS 1.00 (D)}};
  \node[task] (bf) at (2.9,-4.4)   {\textbf{Bug fixing} {\scriptsize weight 0.15}\\[-1pt]
      {\scriptsize FC .70 (B)\quad Lint .10 (C)\quad CC .10 (D)\\[-1pt] Vuln .05 (C)\quad SS .05 (D)}};
  \node[task] (rf) at (8.5,-4.4)   {\textbf{Refactoring} {\scriptsize weight 0.15}\\[-1pt]
      {\scriptsize FC .40 (B)\quad RA .35 (B)\quad CC .10 (D)\\[-1pt] Lint .10 (C)\quad Vuln .05 (C)}};
  \node[task] (tr) at (14.1,-4.4)  {\textbf{Translation} {\scriptsize weight 0.16}\\[-1pt]
      {\scriptsize FC .50 (B)\quad CC .30 (D)\quad Lint .10 (C)\\[-1pt] Vuln .10 (C)}};
  \node[draw=facetsink!35, dashed, rounded corners=3pt, fit=(cg)(tg)(cr)(bf)(rf)(tr), inner sep=5pt] (grp) {};
  \draw[->] (disp.south) -- (disp.south |- grp.north);
  \node[font=\scriptsize\itshape, text=facetsgray] at (8.5,-5.5)
    {the letter after each dimension names how it gathers evidence};
  % evidence classes
  \node[ev] (ea) at (2.65,-6.25)  {\textbf{\textcolor{facetsaccent}{A}} sandboxed; runs a trusted checker or suite};
  \node[ev] (eb) at (6.55,-6.25)  {\textbf{\textcolor{facetsaccent}{B}} sandboxed; runs code, compares or times};
  \node[ev] (ec) at (10.45,-6.25) {\textbf{\textcolor{facetsaccent}{C}} host subprocess; static analyzers only};
  \node[ev] (ed) at (14.35,-6.25) {\textbf{\textcolor{facetsaccent}{D}} no execution; text, tree, or embedding};
  \node[box, fill=facetsaccent!20] (score) at (8.5,-7.85)
    {\textbf{One score per dimension}\\[-1pt]{\scriptsize a value in $[0,1]$ with a status}};
  \coordinate (bus) at (8.5,-7.05);
  \draw (ea.south) |- (bus);
  \draw (ed.south) |- (bus);
  \draw (eb.south) -- (eb.south |- bus);
  \draw (ec.south) -- (ec.south |- bus);
  \draw[->] (bus) -- (score.north);
  % statuses
  \node[status, text width=40mm] (cf) at (4.3,-9.4)
    {\textbf{candidate\_failure}\\[-1pt]{\scriptsize refusal, empty or malformed output,\\[-1pt] failed check, or timeout}};
  \node[status, text width=40mm] (ie) at (11.3,-9.4)
    {\textbf{infrastructure\_error}\\[-1pt]{\scriptsize outage, missing tool,\\[-1pt] broken trusted data, exception}};
  \node[status, fill=facetsred!24, text width=27mm] (ri) at (15.75,-9.4)
    {\textbf{Run incomplete}\\[-1pt]{\scriptsize no official\\[-1pt] final score}};
  \coordinate (split) at (8.5,-8.55);
  \draw (score.south) -- (split);
  \draw[->] (split) -| (cf.north);
  \draw[->] (split) -| (ie.north);
  \draw[->] (ie) -- (ri);
  % aggregation chain
  \node[agg] (a1) at (4.3,-11.0)  {\textbf{Record}\\[-1pt]{\scriptsize weighted sum of dimensions}};
  \node[agg] (a2) at (8.5,-11.0)  {\textbf{Task score}\\[-1pt]{\scriptsize mean over records}};
  \node[agg] (a3) at (12.7,-11.0) {\textbf{Final score}\\[-1pt]{\scriptsize weighted sum of tasks}};
  \draw[->] (cf.south) -- (a1.north);
  \draw[->] (a1) -- (a2);
  \draw[->] (a2) -- (a3);
\end{tikzpicture}%
"""


def f3(v):
    s = ('%.3f' % v).rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


def poly(values, radius):
    return ' -- '.join('(%d:%s)' % (60 * k, f3(v * radius)) for k, v in enumerate(values)) + ' -- cycle'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--runs', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    def write(name, text):
        with open(os.path.join(args.out, name), 'w') as f:
            f.write(text)

    D = fa.build(fa.load_runs(args.runs))
    comps = fa.composites(D)
    fin = dict(zip(D.models, fa.final_scores(D, comps)))
    row = {m: i for i, m in enumerate(D.models)}
    models = sorted(D.models, key=lambda m: -fin[m])            # by final score, as in the model table
    tmean = {m: {t: float(comps[t][row[m]].mean()) for t in TASKS} for m in models}
    cohort = {t: float(np.mean([tmean[m][t] for m in models])) for t in TASKS}
    spread = {t: float(np.std([tmean[m][t] for m in models])) for t in TASKS}
    recs = {m: np.concatenate([comps[t][row[m]][~D.unscored[t][row[m]]] for t in TASKS]) for m in models}

    write('facets_figstyle.tex', STYLE)
    write('fig1_pipeline.tex', FIG1)

    # ---- Figure 2: one small radar per model ----------------------------------
    R, cw, ch = 0.86, 2.8, 2.9
    L = ['%% Figure 2 -- per-task profile of each model. Generated by paper_figures_tikz.py.',
         r'\begin{tikzpicture}[x=1cm,y=1cm,line join=round]']
    for k, m in enumerate(models):
        cx, cy = 1.4 + cw * (k % 3), -ch * (k // 3)
        L.append(r'  \begin{scope}[shift={(%s,%s)}]' % (f3(cx), f3(cy)))
        for r in (0.25, 0.5, 0.75, 1.0):
            L.append(r'    \draw[facetsgrid, line width=0.3pt] %s;' % poly([r] * 6, R))
        L.append(r'    \foreach \a in {0,60,...,300} \draw[facetsgrid, line width=0.3pt] (0,0) -- (\a:%s);' % f3(R))
        L.append(r'    \draw[facetsgray, line width=0.45pt, densely dashed] %s;' % poly([cohort[t] for t in TASKS], R))
        vals = [tmean[m][t] for t in TASKS]
        L.append(r'    \fill[facetsaccent, fill opacity=0.22] %s;' % poly(vals, R))
        L.append(r'    \draw[facetsaccent, line width=0.75pt] %s;' % poly(vals, R))
        for j, t in enumerate(TASKS):
            L.append(r'    \node[font=\scriptsize, text=facetsgray, inner sep=0pt] at (%d:%s) {%s};' % (60 * j, f3(R + 0.25), ABBR[t]))
        L.append(r'    \node[font=\scriptsize, anchor=south, inner sep=0pt] at (0,%s) {%s\strut};' % (f3(R + 0.36), m))
        L.append(r'  \end{scope}')
    ky = -ch * 2 - R - 0.55
    L += [r'  \draw[facetsaccent, line width=0.75pt] (0.15,%s) -- (0.65,%s);' % (f3(ky), f3(ky)),
          r'  \node[font=\scriptsize, anchor=west, inner sep=0pt] at (0.75,%s) {model};' % f3(ky),
          r'  \draw[facetsgray, line width=0.45pt, densely dashed] (1.9,%s) -- (2.4,%s);' % (f3(ky), f3(ky)),
          r'  \node[font=\scriptsize, anchor=west, inner sep=0pt] at (2.5,%s) {mean of the nine models};' % f3(ky),
          r'  \node[font=\scriptsize, anchor=north west, inner sep=0pt, text width=8.25cm, align=left, text=facetsgray] at (0.15,%s)'
          % f3(ky - 0.22),
          r'    {%s. Rings at 25, 50, 75 and 100\%%.};' % ', '.join('%s: %s' % (ABBR[t], LABEL[t].lower()) for t in TASKS),
          r'\end{tikzpicture}%', '']
    write('fig2_radar.tex', '\n'.join(L))

    # ---- Figure 3: shaded table of task means -----------------------------------
    # Shading: 30 -> 8% of the accent colour, 100 -> 100%. Each number is printed in white or in the
    # ink colour, whichever has the higher WCAG contrast with its cell.
    x0, w, h = 3.05, 0.885, 0.46
    lo, hi, p_lo = 30.0, 100.0, 8

    def _lin(c):
        c /= 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    def _lum(rgb):
        return 0.2126 * _lin(rgb[0]) + 0.7152 * _lin(rgb[1]) + 0.0722 * _lin(rgb[2])

    accent, ink = (0x1F, 0x5A, 0x94), (0x1A, 0x1A, 0x1A)

    def shade(v):
        p = int(round(p_lo + (v - lo) / (hi - lo) * (100 - p_lo)))
        lum = _lum(tuple(p / 100.0 * c + (1 - p / 100.0) * 255 for c in accent))
        white_better = 1.05 / (lum + 0.05) > (lum + 0.05) / (_lum(ink) + 0.05)
        return p, ('white' if white_better else 'facetsink')

    L = ['%% Figure 3 -- mean record composite score (percent) of each model on each task.',
         r'\begin{tikzpicture}[x=1cm,y=1cm]']
    for j, t in enumerate(TASKS):
        L.append(r'  \node[font=\scriptsize, anchor=south, align=center, inner sep=1.5pt] at (%s,-0.02) {%s};'
                 % (f3(x0 + (j + 0.5) * w), HEAD2[t]))
    for i, m in enumerate(models):
        y = -(i + 0.5) * h
        L.append(r'  \node[font=\footnotesize, anchor=east, inner sep=0pt] at (%s,%s) {%s};' % (f3(x0 - 0.12), f3(y), m))
        for j, t in enumerate(TASKS):
            v = 100 * tmean[m][t]
            p, ink_colour = shade(round(v, 1))               # shade the value as printed
            L.append(r'  \fill[facetsaccent!%d!white] (%s,%s) rectangle ++(%s,%s);'
                     % (p, f3(x0 + j * w + 0.02), f3(y - h / 2 + 0.02), f3(w - 0.04), f3(h - 0.04)))
            L.append(r'  \node[font=\scriptsize, inner sep=0pt, text=%s] at (%s,%s) {%.1f};'
                     % (ink_colour, f3(x0 + (j + 0.5) * w), f3(y), v))
    yb = -len(models) * h - 0.42
    bx0, bx1 = x0 + 0.02, x0 + len(TASKS) * w - 0.02           # the bar spans the grid
    L.append(r'  \shade[left color=facetsaccent!%d!white, right color=facetsaccent] (%s,%s) rectangle (%s,%s);'
             % (p_lo, f3(bx0), f3(yb), f3(bx1), f3(yb + 0.14)))
    for v in range(int(lo), int(hi) + 1, 10):
        x = bx0 + (v - lo) / (hi - lo) * (bx1 - bx0)
        L.append(r'  \draw[facetsink!75, line width=0.3pt] (%s,%s) -- (%s,%s);' % (f3(x), f3(yb), f3(x), f3(yb - 0.05)))
        L.append(r'  \node[font=\scriptsize, anchor=north, inner sep=1.5pt] at (%s,%s) {%d};' % (f3(x), f3(yb - 0.04), v))
    L += [r'  \node[font=\scriptsize, anchor=east, inner sep=0pt] at (%s,%s) {mean record score (\%%)};'
          % (f3(x0 - 0.12), f3(yb + 0.07)),
          r'\end{tikzpicture}%', '']
    write('fig3_heatmap.tex', '\n'.join(L))

    # ---- Figure 4: horizontal violins of record scores --------------------------
    grid = np.linspace(0.0, 1.0, 81)
    bw, half = 0.045, 0.42
    L = ['%% Figure 4 -- distribution of record composite scores per model (Gaussian kernel density, bandwidth %.3f,' % bw,
         '%% evaluated on [0, 1]; every violin is scaled to the same maximum width).',
         r'\begin{tikzpicture}',
         r'\begin{axis}[facets axis, name=ax, width=5.25cm, height=6.9cm,',
         r'    xmin=0, xmax=1, ymin=0.35, ymax=%s, y dir=reverse,' % f3(len(models) + 0.65),
         r'    xtick={0,0.2,0.4,0.6,0.8,1}, xticklabels={0,0.2,0.4,0.6,0.8,1.0},',
         r'    ytick={1,...,%d}, yticklabels={%s},' % (len(models), ','.join(models)),
         r'    y tick style={draw=none}, y axis line style={draw=none},',
         r'    xmajorgrids, xlabel={Record composite score}]']
    stats = {}
    for k, m in enumerate(models, start=1):
        d = recs[m]
        dens = np.zeros_like(grid)
        dens += np.exp(-0.5 * ((grid[:, None] - d[None, :]) / bw) ** 2).sum(axis=1)
        hgt = half * dens / dens.max()
        up = ' '.join('(%s,%s)' % (f3(x), f3(k - y)) for x, y in zip(grid, hgt))
        down = ' '.join('(%s,%s)' % (f3(x), f3(k + y)) for x, y in zip(grid[::-1], hgt[::-1]))
        L.append(r'  \addplot[draw=facetsaccent, line width=0.4pt, fill=facetsaccent!28, forget plot] coordinates {%s %s (%s,%s)};'
                 % (up, down, f3(grid[0]), f3(k - hgt[0])))
        q1, med, q3 = (float(np.percentile(d, q)) for q in (25, 50, 75))
        stats[m] = (q1, med, q3)
        L.append(r'  \draw[facetsink, line width=1.5pt] (axis cs:%s,%d) -- (axis cs:%s,%d);' % (f3(q1), k, f3(q3), k))
        L.append(r'  \node[circle, draw=facetsink, fill=white, line width=0.5pt, inner sep=1.1pt] at (axis cs:%s,%d) {};'
                 % (f3(med), k))
    L += [r'\end{axis}',
          r'  \node[circle, draw=facetsink, fill=white, line width=0.5pt, inner sep=1.1pt] (km) at ([xshift=3pt,yshift=5.5pt]ax.north west) {};',
          r'  \node[font=\scriptsize, anchor=west, inner sep=2pt] (kmt) at (km.east) {median};',
          r'  \draw[facetsink, line width=1.5pt] ([xshift=6pt]kmt.east) -- ++(9pt,0) coordinate (ke);',
          r'  \node[font=\scriptsize, anchor=west, inner sep=2pt] at (ke) {IQR};',
          r'\end{tikzpicture}%', '']
    write('fig4_violin.tex', '\n'.join(L))

    # ---- Figure 5: final score against parameter count ----------------------------
    xs = np.array([PARAMS[m] for m in models], float)
    ys = np.array([100 * fin[m] for m in models])
    slope, icpt = np.polyfit(xs, ys, 1)
    place = {'gemma4': ('west', 3, 2), 'nemotron-3.5-lightning': ('east', -3, 1), 'qwen3.8': ('north', 0, -3),
             'gpt-oss': ('east', -3, 0), 'qwen3.6': ('west', 3, -1), 'llama3': ('east', -3, 0),
             'ministral-3': ('north west', 2, -2), 'phi4-mini': ('west', 3, 0), 'mistral': ('west', 3, 0)}
    ylo = 5 * np.floor((ys.min() - 2) / 5)
    L = ['%% Figure 5 -- final score against parameter count. Trend: least-squares line through the nine models.',
         r'\begin{tikzpicture}',
         r'\begin{axis}[facets axis, width=6.75cm, height=4.9cm,',
         r'    xmin=0, xmax=75, ymin=%d, ymax=92,' % ylo,
         r'    xtick={0,10,...,70}, ytick={%d,%d,...,90},' % (ylo, ylo + 5),
         r'    grid=major, xlabel={Parameters (billions)}, ylabel={Final score (\%)}]',
         r'  \addplot[facetsgray, line width=0.5pt, densely dashed, domain=0:75, samples=2] {%.4f*x+%.3f};' % (slope, icpt),
         r'  \node[font=\scriptsize, text=facetsgray, anchor=south east, inner sep=2pt] at (axis cs:75,%s) {linear trend};'
         % f3(slope * 75 + icpt - 0.2),
         r'  \addplot[only marks, mark=*, mark size=1.9pt, mark options={fill=facetsaccent, draw=white, line width=0.35pt}]',
         r'    coordinates {%s};' % ' '.join('(%s,%s)' % (f3(x), f3(y)) for x, y in zip(xs, ys))]
    for m, x, y in zip(models, xs, ys):
        anchor, dx, dy = place.get(m, ('west', 3, 0))
        L.append(r'  \node[font=\scriptsize, anchor=%s, inner sep=1.5pt, xshift=%dpt, yshift=%dpt] at (axis cs:%s,%s) {%s};'
                 % (anchor, dx, dy, f3(x), f3(y), m))
    L += [r'\end{axis}', r'\end{tikzpicture}%', '']
    write('fig5_score_vs_size.tex', '\n'.join(L))

    # ---- Figure 6: mean task score across models -----------------------------------
    order = sorted(TASKS, key=lambda t: -cohort[t])
    n = len(order)
    L = ['%% Figure 6 -- mean task score across the nine models; whiskers show one standard deviation.',
         r'\begin{tikzpicture}',
         r'\begin{axis}[facets axis, width=5.55cm, height=3.5cm,',
         r'    xbar, bar width=7.5pt, xmin=0, xmax=110, ymin=0.4, ymax=%s, y dir=reverse,' % f3(n + 0.6),
         r'    xtick={0,20,...,100}, ytick={1,...,%d}, yticklabels={%s},' % (n, ','.join(LABEL[t] for t in order)),
         r'    y tick style={draw=none}, xmajorgrids, xlabel={Mean score (\%)}]',
         r'  \addplot[fill=facetsaccent!55, draw=none, bar shift=0pt,',
         r'      error bars/.cd, x dir=both, x explicit,',
         r'      error bar style={facetsink, line width=0.5pt}, error mark options={facetsink, rotate=90, mark size=2.2pt}]',
         r'    coordinates {%s};' % ' '.join('(%.2f,%d) +- (%.2f,0)' % (100 * cohort[t], k, 100 * spread[t])
                                             for k, t in enumerate(order, start=1))]
    for k, t in enumerate(order, start=1):
        L.append(r'  \node[font=\scriptsize, anchor=west, inner sep=2.5pt] at (axis cs:%.2f,%d) {%.1f};'
                 % (100 * (cohort[t] + spread[t]), k, 100 * cohort[t]))
    L += [r'  \draw[facetsgray, line width=0.5pt, densely dashed] (axis cs:80,0.4) -- (axis cs:80,%s);' % f3(n + 0.6),
          r'  \node[font=\scriptsize, text=facetsgray, anchor=south, inner sep=1.5pt] at (axis cs:80,0.4) {80\% threshold};',
          r'  \node[font=\scriptsize, text=facetsgray, anchor=south west, inner sep=1.5pt] at (axis cs:0,0.4) {whiskers: $\pm 1$ SD across models};',
          r'\end{axis}', r'\end{tikzpicture}%', '']
    write('fig6_task_means.tex', '\n'.join(L))

    lines = ['Values drawn in the figures (models ordered by final score)', '',
             '%-24s ' % 'task means (%)' + ' '.join('%6s' % ABBR[t] for t in TASKS) + '   final   q1/median/q3 of record scores']
    for m in models:
        lines.append('%-24s ' % m + ' '.join('%6.1f' % (100 * tmean[m][t]) for t in TASKS)
                     + '   %5.2f   %.3f / %.3f / %.3f' % ((100 * fin[m],) + stats[m]))
    lines.append('%-24s ' % 'mean across models' + ' '.join('%6.1f' % (100 * cohort[t]) for t in TASKS))
    lines.append('%-24s ' % 'SD across models' + ' '.join('%6.1f' % (100 * spread[t]) for t in TASKS))
    lines.append('linear trend: final = %.4f * parameters_B + %.3f' % (slope, icpt))
    write('figure_values.txt', '\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
