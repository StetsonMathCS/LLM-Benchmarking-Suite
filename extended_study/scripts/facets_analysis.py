#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
facets_analysis.py -- post-hoc analysis of stored FACETS runs.

Reads every run directory under --runs (each holding manifest.json,
summary.json and results.jsonl) and writes tables (CSV + LaTeX) and figures.
It performs no model inference and calls no evaluator: it only re-reads the
per-record results the framework already stored.

Usage:
    python3 facets_analysis.py --runs /path/to/reports/analysis --out /path/to/out

Requires Python >= 3.8 and numpy. matplotlib is optional (figures are skipped
without it).
"""
import argparse
import collections
import csv
import json
import os
import re
import sys

import numpy as np

ABBR = {
    'functional_correctness': 'FC', 'code_consistency': 'CC', 'linting': 'Lint',
    'vulnerabilities': 'Vuln', 'structural_similarity': 'SS', 'runtime_analysis': 'RA',
    'reference_review_similarity': 'RRS', 'reference_test_success': 'RTS',
    'generated_test_effectiveness': 'GTE',
}
# The dimension that says whether the task itself was accomplished.
CORE = {
    'bug_fixing': 'functional_correctness', 'code_generation': 'reference_test_success',
    'refactoring': 'functional_correctness', 'translation': 'functional_correctness',
    'test_generation': 'generated_test_effectiveness', 'code_review': 'reference_review_similarity',
}
BINARY_CORE = ('code_generation', 'bug_fixing', 'refactoring', 'translation')
TASK_ORDER = ['code_generation', 'bug_fixing', 'refactoring', 'translation', 'test_generation', 'code_review']
TASK_LABEL = {
    'code_generation': 'Code generation', 'bug_fixing': 'Bug fixing', 'refactoring': 'Refactoring',
    'translation': 'Translation', 'test_generation': 'Test generation', 'code_review': 'Code review',
}
TASK_SHORT = {
    'code_generation': 'Code gen.', 'bug_fixing': 'Bug fixing', 'refactoring': 'Refactoring',
    'translation': 'Translation', 'test_generation': 'Test gen.', 'code_review': 'Review',
}
DIM_ORDER = ['reference_test_success', 'functional_correctness', 'generated_test_effectiveness',
             'reference_review_similarity', 'runtime_analysis', 'code_consistency', 'linting',
             'vulnerabilities', 'structural_similarity']
# Final scores as printed in the manuscript's Table 3 (percent), for the regression check.
PAPER_TABLE3 = {
    'qwen3.8': 85.68, 'gpt-oss': 84.53, 'gemma4': 83.54, 'llama3': 77.70, 'ministral-3': 73.52,
    'phi4-mini': 68.70, 'nemotron-3.5-lightning': 68.17, 'qwen3.6': 57.41, 'mistral': 56.09,
}


# ----------------------------------------------------------------------------- loading
def rid_key(x):
    try:
        return (0, int(x))
    except (TypeError, ValueError):
        return (1, str(x))


def load_runs(root):
    runs = {}
    for name in sorted(os.listdir(root)):
        d = os.path.join(root, name)
        if not (os.path.isdir(d) and os.path.exists(os.path.join(d, 'results.jsonl'))):
            continue
        with open(os.path.join(d, 'manifest.json')) as f:
            man = json.load(f)
        with open(os.path.join(d, 'summary.json')) as f:
            summ = json.load(f)
        recs, extra_samples = {}, 0
        with open(os.path.join(d, 'results.jsonl')) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                r = json.loads(line)
                if int(r.get('sample_index') or 0) != 0:
                    extra_samples += 1
                    continue
                recs[(r['task'], str(r['record_id']))] = r
        runs[name] = {'manifest': man, 'summary': summ, 'records': recs, 'extra_samples': extra_samples}
    if not runs:
        sys.exit('No run directories with results.jsonl found under %s' % root)
    return runs


def is_empty(rec):
    det = rec.get('details') or {}
    return 'candidate_failure' in det and not isinstance(det.get('candidate_failure'), dict)


def stop_reason(rec):
    llm = rec.get('llm_response') if isinstance(rec.get('llm_response'), dict) else {}
    return rec.get('response_stop_reason') or llm.get('stop_reason')


def dim_score(rec, dim):
    d = (rec.get('details') or {}).get(dim)
    if not isinstance(d, dict):
        return 0.0
    s = d.get('score')
    if s is None or d.get('status') != 'ok':
        return 0.0  # failure policy: a candidate failure scores zero at full weight
    return float(s)


class Data(object):
    pass


def build(runs):
    D = Data()
    D.runs = runs
    first = sorted(runs)[0]
    prof = runs[first]['manifest']['scoring_profile_definition']
    D.task_w = dict(prof['task_weights'])

    def quick_final(run):
        by = collections.defaultdict(list)
        for (t, _rid), r in run['records'].items():
            by[t].append(float(r.get('combined_score') or 0.0))
        return sum(D.task_w[t] * np.mean(v) for t, v in by.items() if t in D.task_w)

    D.models = sorted(runs, key=lambda m: -quick_final(runs[m]))
    M = len(D.models)
    D.dim_w = {t: dict(w) for t, w in prof['dimension_weights'].items()}
    D.tasks = [t for t in TASK_ORDER if t in D.task_w] + [t for t in D.task_w if t not in TASK_ORDER]
    D.notes = []
    for m in D.models:
        p = runs[m]['manifest']['scoring_profile_definition']
        if p['task_weights'] != prof['task_weights'] or p['dimension_weights'] != prof['dimension_weights']:
            D.notes.append('WARNING: %s uses a different scoring profile than %s' % (m, D.models[0]))
        if runs[m]['extra_samples']:
            D.notes.append('WARNING: %s has %d records with sample_index > 0 (ignored)' % (m, runs[m]['extra_samples']))
    D.ids = {}
    for t in D.tasks:
        ids = sorted(set(rid for m in D.models for (tt, rid) in runs[m]['records'] if tt == t), key=rid_key)
        for m in D.models:
            missing = [rid for rid in ids if (t, rid) not in runs[m]['records']]
            for rid in missing:
                # A record with no stored result (for example the server crashed on its prompt).
                runs[m]['records'][(t, rid)] = {'task': t, 'record_id': rid, 'status': 'error', 'combined_score': None,
                                                'details': {}, 'llm_response': {}, '_placeholder': True}
            if missing:
                D.notes.append('NOTE: %s has no stored result for %s record(s) %s; counted as not scored'
                               % (m, t, ', '.join(missing)))
        D.ids[t] = ids
    D.dim, D.stored, D.empty, D.trunc, D.tokens, D.unscored = {}, {}, {}, {}, {}, {}
    for t in D.tasks:
        n = len(D.ids[t])
        D.dim[t] = {d: np.zeros((M, n)) for d in D.dim_w[t]}
        D.stored[t] = np.full((M, n), np.nan)
        D.empty[t] = np.zeros((M, n), dtype=bool)
        D.trunc[t] = np.zeros((M, n), dtype=bool)
        D.tokens[t] = np.full((M, n), np.nan)
        D.unscored[t] = np.zeros((M, n), dtype=bool)
        for i, m in enumerate(D.models):
            for j, rid in enumerate(D.ids[t]):
                r = runs[m]['records'][(t, rid)]
                for d in D.dim_w[t]:
                    D.dim[t][d][i, j] = dim_score(r, d)
                if r.get('combined_score') is not None:
                    D.stored[t][i, j] = float(r['combined_score'])
                D.empty[t][i, j] = is_empty(r)
                D.unscored[t][i, j] = bool(r.get('_placeholder')) or r.get('status') == 'error'
                D.trunc[t][i, j] = (stop_reason(r) == 'length')
                llm = r.get('llm_response') if isinstance(r.get('llm_response'), dict) else {}
                if llm.get('completion_tokens') is not None:
                    D.tokens[t][i, j] = float(llm['completion_tokens'])
    # Final ordering by the recomputed final score (records without a result count as zero).
    order = np.argsort(-final_scores(D, composites(D)), kind='stable')
    if list(order) != list(range(M)):
        D.models = [D.models[i] for i in order]
        for t in D.tasks:
            for d in D.dim[t]:
                D.dim[t][d] = D.dim[t][d][order]
            for arr in (D.stored, D.empty, D.trunc, D.tokens, D.unscored):
                arr[t] = arr[t][order]
    return D


# ----------------------------------------------------------------------------- scoring
def composites(D, dim_w=None, gated=False):
    """Per-record composite for every task -> dict task -> (models, records)."""
    dim_w = dim_w or D.dim_w
    out = {}
    for t in D.tasks:
        w = dim_w[t]
        tot = sum(w.values())
        core = CORE[t]
        if gated and core in w and len(w) > 1:
            aux = sum(w[d] * D.dim[t][d] for d in w if d != core)
            out[t] = (w[core] * D.dim[t][core] + D.dim[t][core] * aux) / tot
        else:
            out[t] = sum(w[d] * D.dim[t][d] for d in w) / tot
    return out


def final_scores(D, comps, task_w=None):
    task_w = task_w or D.task_w
    tot = sum(task_w[t] for t in comps)
    return sum(task_w[t] * comps[t].mean(axis=1) for t in comps) / tot


def drop_dimension(D, dim):
    """Profile with one dimension removed everywhere (weights renormalised)."""
    dw, tw = {}, {}
    for t in D.tasks:
        w = {d: v for d, v in D.dim_w[t].items() if d != dim}
        if w:
            dw[t] = w
            tw[t] = D.task_w[t]
    return dw, tw


def core_only_profile(D):
    return {t: {CORE[t]: 1.0} for t in D.tasks}


def ranks_of(scores):
    """Rank 1 = highest score. Works on (models,) or (models, draws)."""
    order = np.argsort(-scores, axis=0, kind='stable')
    r = np.empty_like(order)
    n = scores.shape[0]
    if scores.ndim == 1:
        r[order] = np.arange(1, n + 1)
    else:
        np.put_along_axis(r, order, np.broadcast_to(np.arange(1, n + 1)[:, None], order.shape), axis=0)
    return r


def kendall_tau(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    n = len(a)
    s = 0.0
    for i in range(n):
        for j in range(i + 1, n):
            s += np.sign(a[i] - a[j]) * np.sign(b[i] - b[j])
    return s / (n * (n - 1) / 2.0)


def kendall_tau_draws(base, draws):
    """tau between a base score vector (models,) and each column of draws (models, K)."""
    n = len(base)
    s = np.zeros(draws.shape[1])
    for i in range(n):
        for j in range(i + 1, n):
            s += np.sign(base[i] - base[j]) * np.sign(draws[i] - draws[j])
    return s / (n * (n - 1) / 2.0)


# ----------------------------------------------------------------------------- output helpers
def write_csv(path, header, rows):
    with open(path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow(r)


def tex_escape(s):
    return str(s).replace('_', r'\_').replace('%', r'\%').replace('&', r'\&').replace('#', r'\#')


def write_tex(path, caption, label, header, rows, colspec=None, star=False, size=r'\small', note=None,
              raw_header=None):
    colspec = colspec or ('l' + 'r' * (len(header) - 1))
    env = 'table*' if star else 'table'
    lines = [r'\begin{%s}[t]' % env, r'\centering', size, r'\caption{%s}' % caption, r'\label{%s}' % label,
             r'\begin{tabular}{%s}' % colspec, r'\toprule']
    if raw_header:
        lines.extend(raw_header)
    else:
        lines.append(' & '.join(header) + r' \\')
    lines.append(r'\midrule')
    for r in rows:
        if isinstance(r, str) and r == 'MIDRULE':
            lines.append(r'\midrule')
        else:
            lines.append(' & '.join(str(x) for x in r) + r' \\')
    lines += [r'\bottomrule', r'\end{tabular}']
    if note:
        lines.append(r'\par\vspace{2pt}{\footnotesize %s}' % note)
    lines.append(r'\end{%s}' % env)
    with open(path, 'w') as f:
        f.write('\n'.join(lines) + '\n')


def pct(x, nd=1):
    return ('%.' + str(nd) + 'f') % (100.0 * x)


# ----------------------------------------------------------------------------- bootstrap
def humaneval_overlap(D):
    """Column indices tying test-generation records to the code-generation record of the same problem."""
    if 'code_generation' not in D.tasks or 'test_generation' not in D.tasks:
        return None, 'no overlap handling (tasks missing)'
    ep = {'code_generation': {}, 'test_generation': {}}
    for m in D.models:
        for (t, rid), r in D.runs[m]['records'].items():
            if t in ep:
                for d in (r.get('details') or {}).values():
                    if isinstance(d, dict) and isinstance(d.get('details'), dict) and d['details'].get('entry_point'):
                        ep[t][rid] = d['details']['entry_point']
    cg_ids, tg_ids = D.ids['code_generation'], D.ids['test_generation']
    same = [rid for rid in tg_ids
            if rid in ep['test_generation'] and ep['code_generation'].get(rid) == ep['test_generation'][rid]]
    if len(same) != len(tg_ids):
        return None, ('entry points matched for only %d of %d test-generation records; '
                      'records resampled independently' % (len(same), len(tg_ids)))
    cg_pos = {rid: k for k, rid in enumerate(cg_ids)}
    tg_set = set(tg_ids)
    cg_ov = np.array([cg_pos[rid] for rid in tg_ids])
    tg_ov = np.arange(len(tg_ids))
    cg_rest = np.array([k for k, rid in enumerate(cg_ids) if rid not in tg_set], dtype=int)
    return (cg_ov, tg_ov, cg_rest), ('%d test-generation records share a HumanEval problem with a code-generation '
                                     'record (same id and entry point); those pairs are resampled together'
                                     % len(tg_ids))


def bootstrap(D, comp_sets, B, rng, overlap, chunk=500):
    """comp_sets: dict name -> comps. Same resampled indices for every set and model (paired)."""
    M = len(D.models)
    finals = {k: np.empty((M, B)) for k in comp_sets}
    task_means = {t: np.empty((M, B)) for t in D.tasks}
    first = list(comp_sets)[0]
    tot_w = sum(D.task_w[t] for t in D.tasks)
    for start in range(0, B, chunk):
        b = min(chunk, B - start)
        idx = {}
        for t in D.tasks:
            n = len(D.ids[t])
            idx[t] = rng.integers(0, n, size=(b, n))
        if overlap is not None:
            cg_ov, tg_ov, cg_rest = overlap
            pick = rng.integers(0, len(cg_ov), size=(b, len(cg_ov)))
            parts = [cg_ov[pick]]
            if len(cg_rest):
                parts.append(cg_rest[rng.integers(0, len(cg_rest), size=(b, len(cg_rest)))])
            idx['code_generation'] = np.concatenate(parts, axis=1)
            idx['test_generation'] = tg_ov[pick]
        for k, comps in comp_sets.items():
            acc = np.zeros((M, b))
            for t in D.tasks:
                tm = comps[t][:, idx[t]].mean(axis=2)
                acc += D.task_w[t] * tm
                if k == first:
                    task_means[t][:, start:start + b] = tm
            finals[k][:, start:start + b] = acc / tot_w
    return finals, task_means


# ----------------------------------------------------------------------------- failure causes
EXC_RE = re.compile(r'([A-Za-z_]+(?:Error|Exception))')


def classify(rec, task):
    """Return (category, diagnostic, exception)."""
    det = rec.get('details') or {}
    truncated = (stop_reason(rec) == 'length')
    if rec.get('_placeholder'):
        return 'not_scored', 'no stored result for this record', ''
    if is_empty(rec):
        return ('empty_at_token_limit' if truncated else 'empty_other'), str(det.get('candidate_failure')), ''
    core = det.get(CORE[task])
    if not isinstance(core, dict):
        return 'other', '', ''
    dd = core.get('details') if isinstance(core.get('details'), dict) else {}
    diag = str(dd.get('diagnostic') or '')
    ex = dd.get('generated_execution') or dd.get('execution') or {}
    ex = ex if isinstance(ex, dict) else {}
    stderr = str(ex.get('stderr') or '')
    found = EXC_RE.findall(stderr)
    exc = found[-1] if found else ''
    if core.get('status') == 'ok':
        if task == 'test_generation' and float(core.get('score') or 0) <= 0:
            return 'tests_detect_nothing', diag, exc
        return 'pass', diag, exc
    if truncated:
        return 'truncated_nonempty', diag, exc
    if ex.get('timed_out') or dd.get('timeout'):
        return 'timeout', diag, exc
    if task == 'test_generation':
        return 'invalid_tests', re.sub(r'at line \d+.*', '', diag).strip(), exc
    if task == 'code_generation':
        if dd.get('checks_invoked') is False:
            return 'crashed_before_checks', diag, exc
        return 'failed_reference_checks', diag, exc
    if dd.get('match') is False:
        if ex.get('exit_code') not in (0, None):
            return 'runtime_error', diag, exc
        return 'wrong_output', diag, exc
    return 'runtime_error', diag, exc


def format_only_mismatch(rec, task):
    """True when an output mismatch disappears after removing whitespace and unifying quote characters."""
    core = (rec.get('details') or {}).get(CORE[task])
    if not isinstance(core, dict) or core.get('status') == 'ok':
        return None
    dd = core.get('details') if isinstance(core.get('details'), dict) else {}
    if dd.get('match') is not False or dd.get('expected_output') is None or dd.get('generated_output') is None:
        return None

    def norm(s):
        return re.sub(r'\s+', '', str(s)).replace("'", '"')

    return norm(dd['expected_output']) == norm(dd['generated_output'])


# ----------------------------------------------------------------------------- main analysis
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--runs', required=True, help='directory holding one sub-directory per model run')
    ap.add_argument('--out', required=True, help='output directory (created if missing)')
    ap.add_argument('--bootstrap', type=int, default=10000)
    ap.add_argument('--draws', type=int, default=10000)
    ap.add_argument('--concentration', type=float, default=50.0,
                    help='Dirichlet concentration for the centred weight perturbation')
    ap.add_argument('--seed', type=int, default=20261111)
    ap.add_argument('--no-figures', action='store_true')
    ap.add_argument('--skip-paper-check', action='store_true',
                    help='do not compare final scores with the manuscript Table 3 (use for reruns)')
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    def out(name):
        return os.path.join(args.out, name)

    rng = np.random.default_rng(args.seed)

    D = build(load_runs(args.runs))
    models, tasks, M = D.models, D.tasks, len(D.models)
    S = []  # lines of the plain-text summary
    S.append('# FACETS post-hoc analysis')
    S.append('')
    S.append('Models (%d): %s' % (M, ', '.join(models)))
    S.append('Records per task: ' + ', '.join('%s %d' % (t, len(D.ids[t])) for t in tasks))
    for n in D.notes:
        S.append(n)

    # ---- 01 regression check -------------------------------------------------
    comps = composites(D)
    fin = final_scores(D, comps)
    lines = ['Regression check: scores recomputed from stored per-record dimension results', '']
    worst_rec = 0.0
    for t in tasks:
        diff = np.nanmax(np.abs(comps[t] - D.stored[t]))
        worst_rec = max(worst_rec, float(diff))
        lines.append('max |recomputed - stored| record composite, %-16s %.2e' % (t + ':', diff))
    lines.append('')
    lines.append('%-26s %10s %10s %10s %10s' % ('model', 'recomputed', 'summary', 'paper', 'match'))
    all_ok = True
    n_unscored = [int(sum(D.unscored[t][i].sum() for t in tasks)) for i in range(M)]
    for i, m in enumerate(models):
        summ = D.runs[m]['summary'].get('final_score')
        paper = None if args.skip_paper_check else PAPER_TABLE3.get(m)
        ok = (summ is None or abs(fin[i] - float(summ)) < 5.1e-5) and (paper is None or abs(100 * fin[i] - paper) < 0.0051)
        all_ok = all_ok and ok
        note = 'yes' if ok else 'NO'
        if summ is None:
            note = 'no official score (%d not scored)' % n_unscored[i]
        lines.append('%-26s %10.4f %10s %10s %10s' % (m, fin[i], ('%.4f' % float(summ)) if summ is not None else '-',
                                                     ('%.2f' % paper) if paper is not None else '-', note))
    worst_task = 0.0
    for t in tasks:
        for i, m in enumerate(models):
            if D.unscored[t][i].any():
                continue
            sm = ((D.runs[m]['summary'].get('task_scores') or {}).get(t) or {}).get('mean_score')
            if sm is not None:
                worst_task = max(worst_task, abs(comps[t][i].mean() - float(sm)))
    lines.append('')
    lines.append('max |recomputed - summary| task mean: %.2e (summary values are rounded to 4 decimals)' % worst_task)
    lines.append('RESULT: %s' % ('all final scores reproduced' if all_ok else 'MISMATCH - inspect before using other outputs'))
    with open(out('01_regression_check.txt'), 'w') as f:
        f.write('\n'.join(lines) + '\n')
    S += ['', '## 1. Regression check',
          'Final scores reproduced from stored records: %s (largest per-record difference %.1e).'
          % ('yes, for every run that has an official score' if all_ok else 'NO', worst_rec)]
    comps_upper = {t: np.where(D.unscored[t], 1.0, comps[t]) for t in tasks}
    fin_upper = final_scores(D, comps_upper)
    write_csv(out('17_unscored_bounds.csv'),
              ['model', 'records_not_scored', 'final_pct_counting_them_as_scored_here', 'final_pct_if_they_had_full_marks'],
              [[m, n_unscored[i], pct(fin[i], 2), pct(fin_upper[i], 2)] for i, m in enumerate(models)])
    if any(n_unscored):
        S += ['', '## 1b. Records without an official score',
              'These records are counted with the dimension scores that were recorded (zero where none). '
              'The upper figure assumes full marks on them.']
        for i, m in enumerate(models):
            if n_unscored[i]:
                S.append('- %-24s %d record(s) not scored: final between %.2f%% and %.2f%%'
                         % (m, n_unscored[i], 100 * fin[i], 100 * fin_upper[i]))

    # ---- 02 run metadata -------------------------------------------------------
    rows = []
    for m in models:
        man = D.runs[m]['manifest']
        req = man.get('requested_generation_settings') or {}
        prof = man.get('scoring_profile_definition') or {}
        rows.append([m, man.get('model'), man.get('evaluator_version'), str(man.get('scoring_profile_hash'))[:8],
                     str((man.get('git') or {}).get('sha'))[:8], (man.get('git') or {}).get('dirty'),
                     'provider default' if req.get('temperature') is None else req.get('temperature'),
                     req.get('max_tokens'), prof.get('samples_per_problem'),
                     str(man.get('started_at'))[:10], str(man.get('completed_at'))[:10]])
    hdr = ['model', 'ollama_tag', 'evaluator', 'profile_hash', 'git_sha', 'git_dirty', 'temperature',
           'max_tokens', 'samples', 'started', 'completed']
    write_csv(out('02_run_metadata.csv'), hdr, rows)
    evals, hashes = sorted(set(str(r[2]) for r in rows)), sorted(set(r[3] for r in rows))
    write_tex(out('02_run_metadata.tex'), 'Run configuration recorded in each manifest.', 'tab:runmeta',
              ['Model', 'Ollama tag', 'Commit', 'Temperature', 'Max tokens', 'Samples'],
              [[tex_escape(r[0]), r'\texttt{%s}' % tex_escape(r[1]),
                r'\texttt{%s}%s' % (r[4], r'$^{*}$' if r[5] else ''), r[6], r[7], r[8]] for r in rows],
              colspec='llllrr', star=True, size=r'\footnotesize',
              note=r'Evaluator version: %s. Scoring-profile hash: \texttt{%s}. '
                   r'$^{*}$ Working tree had uncommitted changes when the run was made.'
                   % (tex_escape(', '.join(evals)), ', '.join(hashes)))
    token_limit = rows[0][7]
    shas = collections.Counter(r[4] for r in rows)
    S += ['', '## 2. Run configuration',
          'Temperature recorded in manifests: %s.' % ', '.join(sorted(set(str(r[6]) for r in rows))),
          'Samples per record: %s. Max tokens: %s.' % (', '.join(sorted(set(str(r[8]) for r in rows))),
                                                      ', '.join(sorted(set(str(r[7]) for r in rows)))),
          'Evaluator versions: %s. Scoring-profile hashes: %s.' % (', '.join(sorted(set(str(r[2]) for r in rows))),
                                                                  ', '.join(sorted(set(r[3] for r in rows)))),
          'Git commits: %s. Runs made with uncommitted changes: %d of %d.'
          % (', '.join('%s (%d runs)' % kv for kv in shas.items()), sum(1 for r in rows if r[5]), M)]

    # ---- 03 dimension-level means ---------------------------------------------
    cells = [(t, d) for t in tasks
             for d in sorted(D.dim_w[t], key=lambda x, t=t: (x != CORE[t], DIM_ORDER.index(x) if x in DIM_ORDER else 99))]
    cell_mean = np.array([[D.dim[t][d][i].mean() for (t, d) in cells] for i in range(M)])  # (M, cells)
    rows = []
    for i, m in enumerate(models):
        for c, (t, d) in enumerate(cells):
            nonempty = ~D.empty[t][i]
            rows.append([m, t, d, len(D.ids[t]), '%.4f' % cell_mean[i, c], int(D.empty[t][i].sum()),
                         ('%.4f' % D.dim[t][d][i][nonempty].mean()) if nonempty.any() else ''])
    write_csv(out('03_dimension_means.csv'), ['model', 'task', 'dimension', 'records', 'mean_all_records',
                                              'empty_outputs', 'mean_nonempty_only'], rows)
    head1 = ['']
    cm, pos = [], 2
    for t in tasks:
        k = sum(1 for c in cells if c[0] == t)
        head1.append(r'\multicolumn{%d}{c}{%s}' % (k, TASK_SHORT.get(t, tex_escape(t))))
        cm.append(r'\cmidrule(lr){%d-%d}' % (pos, pos + k - 1))
        pos += k
    head2 = ['Model'] + [ABBR.get(d, d) for (t, d) in cells]
    write_tex(out('03_dimension_means.tex'),
              'Mean score of every task--dimension pair (all planned records; failed and empty outputs count as zero).',
              'tab:dimmeans', head2,
              [[tex_escape(m)] + ['%.2f' % v for v in cell_mean[i]] for i, m in enumerate(models)],
              colspec='l' + 'r' * len(cells), star=True, size=r'\footnotesize\setlength{\tabcolsep}{2.7pt}',
              raw_header=[' & '.join(head1) + r' \\', ' '.join(cm), ' & '.join(head2) + r' \\'])

    # ---- 13 spread / saturation of each dimension ------------------------------
    spread_rows = []
    for c, (t, d) in enumerate(cells):
        col = cell_mean[:, c]
        allv = D.dim[t][d]
        ne = ~D.empty[t]
        spread_rows.append([t, d, D.dim_w[t][d], '%.4f' % col.min(), '%.4f' % col.max(), '%.4f' % (col.max() - col.min()),
                            '%.4f' % col.std(ddof=1), '%.4f' % (allv[ne] >= 0.999999).mean(), '%.4f' % allv[ne].mean()])
    write_csv(out('13_dimension_spread.csv'), ['task', 'dimension', 'weight_in_task', 'min_model_mean', 'max_model_mean',
                                               'range_across_models', 'sd_across_models',
                                               'share_of_nonempty_records_at_1.0', 'mean_nonempty_records'], spread_rows)

    # ---- 04/05 bootstrap, alternative composites --------------------------------
    comps_core = composites(D, core_only_profile(D))
    comps_gate = composites(D, gated=True)
    fin_core = final_scores(D, comps_core)
    fin_gate = final_scores(D, comps_gate)
    overlap, overlap_note = humaneval_overlap(D)
    finals_b, taskmeans_b = bootstrap(D, collections.OrderedDict([('published', comps), ('core_only', comps_core),
                                                                  ('gated', comps_gate)]),
                                      args.bootstrap, rng, overlap)
    fb = finals_b['published']
    lo, hi = np.percentile(fb, [2.5, 97.5], axis=1)
    rk_b = ranks_of(fb)
    p_first = (rk_b == 1).mean(axis=1)
    rk_lo, rk_hi = np.percentile(rk_b, [2.5, 97.5], axis=1)
    r_pub, r_core, r_gate = ranks_of(fin), ranks_of(fin_core), ranks_of(fin_gate)
    lo_c, hi_c = np.percentile(finals_b['core_only'], [2.5, 97.5], axis=1)
    lo_g, hi_g = np.percentile(finals_b['gated'], [2.5, 97.5], axis=1)
    rows = []
    for i, m in enumerate(models):
        rows.append([m, pct(fin[i], 2), pct(lo[i], 2), pct(hi[i], 2), int(r_pub[i]), '%d-%d' % (rk_lo[i], rk_hi[i]),
                     '%.3f' % p_first[i], pct(fin_core[i], 2), pct(lo_c[i], 2), pct(hi_c[i], 2), int(r_core[i]),
                     pct(fin_gate[i], 2), pct(lo_g[i], 2), pct(hi_g[i], 2), int(r_gate[i])])
    write_csv(out('04_final_scores_ci.csv'),
              ['model', 'final_pct', 'ci95_low', 'ci95_high', 'rank', 'rank_95pct_range', 'p_rank_1',
               'core_only_pct', 'core_ci_low', 'core_ci_high', 'core_rank',
               'gated_pct', 'gated_ci_low', 'gated_ci_high', 'gated_rank'], rows)
    write_tex(out('04_final_scores_ci.tex'),
              'Final composite score with paired bootstrap 95\\%% intervals (%s resamples of records within task), '
              'compared with a correctness-only score and a correctness-gated composite.' % format(args.bootstrap, ','),
              'tab:finalci',
              ['Model', 'Final (\\%)', '95\\% CI', 'Rank', 'Rank range', 'Core only (\\%)', 'Rank', 'Gated (\\%)', 'Rank'],
              [[tex_escape(r[0]), '%.1f' % float(r[1]), '[%.1f, %.1f]' % (float(r[2]), float(r[3])), r[4],
                r[5].replace('-', '--'), '%.1f' % float(r[7]), r[10], '%.1f' % float(r[11]), r[14]] for r in rows],
              colspec='lrcrcrrrr', star=True,
              note='Core only: each task scored by its task-completion dimension alone. Gated: auxiliary dimensions '
                   'count only in proportion to the task-completion dimension. Rank range: 2.5th--97.5th percentile '
                   'of bootstrap ranks.')
    pw = np.array([[(fb[i] > fb[j]).mean() if i != j else np.nan for j in range(M)] for i in range(M)])
    write_csv(out('05_pairwise_prob_row_beats_col.csv'), ['model'] + models,
              [[m] + [('%.3f' % pw[i, j]) if i != j else '' for j in range(M)] for i, m in enumerate(models)])
    rows = []
    for t in tasks:
        tlo, thi = np.percentile(taskmeans_b[t], [2.5, 97.5], axis=1)
        for i, m in enumerate(models):
            rows.append([m, t, len(D.ids[t]), pct(comps[t][i].mean(), 2), pct(tlo[i], 2), pct(thi[i], 2)])
    write_csv(out('04b_task_means_ci.csv'), ['model', 'task', 'records', 'task_mean_pct', 'ci95_low', 'ci95_high'], rows)
    undecided = [(models[i], models[i + 1], pw[i, i + 1]) for i in range(M - 1) if pw[i, i + 1] < 0.95]
    S += ['', '## 3. Uncertainty (paired bootstrap, %d resamples)' % args.bootstrap, 'Clustering: %s.' % overlap_note]
    for i, m in enumerate(models):
        S.append('- %-24s %.2f%%  95%% CI [%.2f, %.2f]  rank %d (range %d-%d)  P(rank 1) = %.3f'
                 % (m, 100 * fin[i], 100 * lo[i], 100 * hi[i], r_pub[i], rk_lo[i], rk_hi[i], p_first[i]))
    S.append('Adjacent pairs in the published order that the bootstrap does not separate at 95%:')
    for a, b, p in undecided:
        S.append('- %s over %s: P = %.3f' % (a, b, p))
    if not undecided:
        S.append('- none')

    # ---- 06 ranks under alternative profiles -----------------------------------
    profiles = collections.OrderedDict()
    profiles['published'] = fin
    profiles['equal_task_weights'] = final_scores(D, comps, {t: 1.0 for t in tasks})
    profiles['core_only'] = fin_core
    profiles['gated'] = fin_gate
    aux_dims = sorted(set(d for t in tasks for d in D.dim_w[t] if d != CORE[t]),
                      key=lambda x: DIM_ORDER.index(x) if x in DIM_ORDER else 99)
    for d in aux_dims:
        dw, tw = drop_dimension(D, d)
        sub = Data()
        sub.tasks, sub.dim, sub.dim_w = [t for t in tasks if t in dw], D.dim, dw
        profiles['without_' + ABBR.get(d, d)] = final_scores(sub, composites(sub, dw), tw)
    keys = list(profiles)

    def prof_label(k):
        fixed = {'published': 'Published', 'equal_task_weights': 'Equal tasks', 'core_only': 'Core only', 'gated': 'Gated'}
        return fixed.get(k, 'No ' + k[len('without_'):] if k.startswith('without_') else tex_escape(k))

    prof_rank = {k: ranks_of(profiles[k]) for k in keys}
    taus = {k: kendall_tau(fin, profiles[k]) for k in keys}
    write_csv(out('06_rank_profiles.csv'), ['model'] + [x for k in keys for x in (k + '_pct', k + '_rank')],
              [[m] + [x for k in keys for x in (pct(profiles[k][i], 2), int(prof_rank[k][i]))] for i, m in enumerate(models)])
    write_csv(out('06_rank_profiles_kendall_tau.csv'),
              ['profile', 'kendall_tau_vs_published', 'models_changing_rank', 'largest_rank_change'],
              [[k, '%.3f' % taus[k], int((prof_rank[k] != r_pub).sum()), int(np.abs(prof_rank[k] - r_pub).max())] for k in keys])
    write_tex(out('06_rank_profiles.tex'),
              "Model rank under alternative scoring profiles. Kendall's $\\tau$ is against the published ranking.",
              'tab:rankprofiles', ['Model'] + [prof_label(k) for k in keys],
              [[tex_escape(m)] + [int(prof_rank[k][i]) for k in keys] for i, m in enumerate(models)]
              + ['MIDRULE', [r"Kendall's $\tau$"] + ['%.2f' % taus[k] for k in keys]],
              colspec='l' + 'r' * len(keys), star=True, size=r'\footnotesize',
              note='Equal tasks: all six tasks weighted equally. Core only: task-completion dimension alone. '
                   'Gated: auxiliary dimensions count only in proportion to task completion. '
                   'No X: dimension X removed and the remaining weights renormalised.')
    S += ['', '## 4. Does the composite change the ranking?']
    for k in keys[1:]:
        moved = ['%s %d->%d' % (models[i], r_pub[i], prof_rank[k][i]) for i in range(M) if prof_rank[k][i] != r_pub[i]]
        S.append('- %-20s Kendall tau %.3f; rank changes: %s' % (k, taus[k], ', '.join(moved) if moved else 'none'))

    # ---- 07 random weight perturbation -----------------------------------------
    K = args.draws
    task_mat = {t: np.stack([D.dim[t][d].mean(axis=1) for d in D.dim_w[t]], axis=1) for t in tasks}  # (M, dims)
    w0_task = np.array([D.task_w[t] for t in tasks], float)
    w0_task = w0_task / w0_task.sum()

    def draw_scores(mode):
        if mode == 'uniform':
            tw = rng.dirichlet(np.ones(len(tasks)), size=K)
        else:
            tw = rng.dirichlet(args.concentration * w0_task, size=K)
        sc = np.zeros((M, K))
        for ti, t in enumerate(tasks):
            w0 = np.array([D.dim_w[t][d] for d in D.dim_w[t]], float)
            w0 = w0 / w0.sum()
            if len(w0) == 1 or mode == 'task_only':
                dw = np.tile(w0, (K, 1))
            elif mode == 'uniform':
                dw = rng.dirichlet(np.ones(len(w0)), size=K)
            else:
                dw = rng.dirichlet(args.concentration * w0, size=K)
            sc += tw[:, ti][None, :] * (task_mat[t] @ dw.T)
        return sc

    scenarios = collections.OrderedDict([('task_weights_perturbed', 'task_only'),
                                         ('task_and_dimension_weights_perturbed', 'both'),
                                         ('uniform_random_weights', 'uniform')])
    sens, rows = {}, []
    top = int(np.argmin(r_pub))
    for name, mode in scenarios.items():
        sc = draw_scores(mode)
        rk = ranks_of(sc)
        tau = kendall_tau_draws(fin, sc)
        sens[name] = {'rank': rk, 'tau': tau}
        for i, m in enumerate(models):
            q5, q50, q95 = np.percentile(rk[i], [5, 50, 95])
            rows.append([name, m, int(r_pub[i]), int(q50), int(q5), int(q95), '%.3f' % (rk[i] == 1).mean(),
                         '%.3f' % (rk[i] == r_pub[i]).mean()])
    write_csv(out('07_weight_sensitivity.csv'), ['scenario', 'model', 'published_rank', 'median_rank', 'rank_p5', 'rank_p95',
                                                 'p_rank_1', 'p_same_rank_as_published'], rows)
    write_csv(out('07_weight_sensitivity_tau.csv'),
              ['scenario', 'mean_kendall_tau', 'p5_kendall_tau', 'share_of_draws_with_identical_ranking',
               'share_of_draws_with_same_top_model'],
              [[name, '%.3f' % sens[name]['tau'].mean(), '%.3f' % np.percentile(sens[name]['tau'], 5),
                '%.3f' % (sens[name]['tau'] >= 0.999999).mean(), '%.3f' % (sens[name]['rank'][top] == 1).mean()]
               for name in scenarios])
    main_s = 'task_and_dimension_weights_perturbed'
    write_tex(out('07_weight_sensitivity.tex'),
              'Rank stability under %s random weight vectors. Centred: Dirichlet draws around the published task and '
              'dimension weights (concentration %g). Uniform: weights drawn uniformly from the simplex.'
              % (format(K, ','), args.concentration),
              'tab:weightsens',
              ['Model', 'Publ.', '5--95\\%', '$P$(1st)', '5--95\\%', '$P$(1st)'],
              [[tex_escape(m), int(r_pub[i]),
                '%d--%d' % tuple(np.percentile(sens[main_s]['rank'][i], [5, 95])),
                '%.2f' % (sens[main_s]['rank'][i] == 1).mean(),
                '%d--%d' % tuple(np.percentile(sens['uniform_random_weights']['rank'][i], [5, 95])),
                '%.2f' % (sens['uniform_random_weights']['rank'][i] == 1).mean()] for i, m in enumerate(models)],
              colspec='lrcrcr', size=r'\footnotesize\setlength{\tabcolsep}{4pt}',
              raw_header=[r' & & \multicolumn{2}{c}{Centred} & \multicolumn{2}{c}{Uniform} \\',
                          r'\cmidrule(lr){3-4} \cmidrule(lr){5-6}',
                          r'Model & Publ. & 5--95\% & $P$(1st) & 5--95\% & $P$(1st) \\'],
              note='Publ.: published rank. 5--95\\%: 5th to 95th percentile of the rank across draws.')
    S += ['', '## 5. Weight sensitivity (%d draws per scenario)' % K]
    for name in scenarios:
        tau, rk = sens[name]['tau'], sens[name]['rank']
        S.append('- %-38s mean Kendall tau %.3f; identical ranking in %.1f%% of draws; published top model stays first in %.1f%%'
                 % (name, tau.mean(), 100 * (tau >= 0.999999).mean(), 100 * (rk[top] == 1).mean()))

    # ---- 08 sweep of the CC weight in code generation ---------------------------
    if 'code_generation' in tasks and 'code_consistency' in D.dim_w['code_generation']:
        rows = []
        for wcc in np.round(np.arange(0.0, 0.6001, 0.05), 2):
            dw = {t: dict(D.dim_w[t]) for t in tasks}
            others = [d for d in dw['code_generation'] if d != 'code_consistency']
            rest = sum(D.dim_w['code_generation'][d] for d in others)
            for d in others:
                dw['code_generation'][d] = D.dim_w['code_generation'][d] / rest * (1 - wcc)
            dw['code_generation']['code_consistency'] = float(wcc)
            f = final_scores(D, composites(D, dw))
            rk = ranks_of(f)
            rows.append(['%.2f' % wcc] + [x for i in range(M) for x in (pct(f[i], 2), int(rk[i]))])
        write_csv(out('08_cc_weight_sweep.csv'),
                  ['cc_weight_in_code_generation'] + [x for m in models for x in (m + '_pct', m + '_rank')], rows)

    # ---- 09 quality among functionally correct outputs --------------------------
    rows, pooled = [], collections.OrderedDict()
    qdims = ('code_consistency', 'linting', 'vulnerabilities', 'runtime_analysis', 'structural_similarity')
    for t in tasks:
        if t not in BINARY_CORE:
            continue
        for i, m in enumerate(models):
            ok = D.dim[t][CORE[t]][i] >= 0.999999
            n_ok = int(ok.sum())
            row = [m, t, len(D.ids[t]), n_ok]
            for d in qdims:
                if d in D.dim_w[t] and n_ok:
                    below = int((D.dim[t][d][i][ok] < 0.999999).sum())
                    row += [below, '%.4f' % (below / float(n_ok)), '%.4f' % D.dim[t][d][i][ok].mean()]
                    acc = pooled.setdefault((t, d), [0, 0])
                    acc[0] += below
                    acc[1] += n_ok
                else:
                    row += ['', '', '']
            rows.append(row)
    hdr = ['model', 'task', 'records', 'functionally_correct']
    for d in qdims:
        a = ABBR[d]
        hdr += ['%s_below_1' % a, '%s_share_below_1' % a, '%s_mean' % a]
    write_csv(out('09_quality_among_correct.csv'), hdr, rows)
    write_csv(out('09b_quality_among_correct_pooled.csv'),
              ['task', 'dimension', 'correct_outputs_all_models', 'with_score_below_1', 'share'],
              [[t, d, v[1], v[0], '%.4f' % (v[0] / float(v[1]))] for (t, d), v in pooled.items()])
    S += ['', '## 6. What the quality dimensions flag among functionally correct outputs (all models pooled)']
    for (t, d), v in pooled.items():
        S.append('- %-16s %-5s %4d of %4d correct outputs score below 1.0 (%.1f%%)'
                 % (t, ABBR.get(d, d), v[0], v[1], 100.0 * v[0] / v[1]))

    # ---- 10 credit earned by outputs that fail the task --------------------------
    rows, pooled_fail = [], collections.OrderedDict()
    for t in tasks:
        if t not in BINARY_CORE:
            continue
        vals_all = []
        for i, m in enumerate(models):
            fail = (D.dim[t][CORE[t]][i] < 0.999999) & (~D.empty[t][i])
            vals = comps[t][i][fail]
            vals_all.append(vals)
            rows.append([m, t, int(fail.sum()), ('%.4f' % vals.mean()) if len(vals) else '',
                         ('%.4f' % vals.max()) if len(vals) else ''])
        va = np.concatenate(vals_all)
        pooled_fail[t] = (len(va), float(va.mean()) if len(va) else float('nan'), float(va.max()) if len(va) else float('nan'))
        rows.append(['ALL MODELS', t, len(va), ('%.4f' % va.mean()) if len(va) else '', ('%.4f' % va.max()) if len(va) else ''])
    write_csv(out('10_credit_for_failed_outputs.csv'), ['model', 'task', 'nonempty_outputs_failing_core_dimension',
                                                        'mean_composite_awarded', 'max_composite_awarded'], rows)
    S += ['', '## 7. Composite credit awarded to non-empty outputs that fail the task (all models pooled)']
    for t, (n, mean, mx) in pooled_fail.items():
        S.append('- %-16s %4d failing outputs, mean composite %.3f, maximum %.3f' % (t, n, mean, mx))

    # ---- 11 failure causes, 12 tokens --------------------------------------------
    cats = ['pass', 'tests_detect_nothing', 'empty_at_token_limit', 'empty_other', 'truncated_nonempty', 'timeout',
            'crashed_before_checks', 'failed_reference_checks', 'runtime_error', 'wrong_output', 'invalid_tests',
            'not_scored', 'other']
    counts = {m: {t: collections.Counter() for t in tasks} for m in models}
    diag = collections.Counter()
    fmt = {m: collections.Counter() for m in models}
    for m in models:
        for t in tasks:
            for rid in D.ids[t]:
                r = D.runs[m]['records'][(t, rid)]
                c, dg, exc = classify(r, t)
                counts[m][t][c] += 1
                if c != 'pass':
                    diag[(m, t, c, dg, exc)] += 1
                fo = format_only_mismatch(r, t)
                if fo is not None:
                    fmt[m][(t, 'mismatch')] += 1
                    if fo:
                        fmt[m][(t, 'format_only')] += 1
    used = [c for c in cats if any(counts[m][t][c] for m in models for t in tasks)]
    write_csv(out('11_failure_breakdown.csv'), ['model', 'task', 'records'] + used,
              [[m, t, len(D.ids[t])] + [counts[m][t][c] for c in used] for m in models for t in tasks])
    tot = {m: collections.Counter() for m in models}
    for m in models:
        for t in tasks:
            tot[m].update(counts[m][t])
    n_all = sum(len(D.ids[t]) for t in tasks)
    write_csv(out('11a_failure_breakdown_by_model.csv'), ['model', 'records'] + used,
              [[m, n_all] + [tot[m][c] for c in used] for m in models])
    short = {'pass': 'Pass', 'tests_detect_nothing': 'No kill', 'empty_at_token_limit': 'Empty',
             'empty_other': 'Empty (other)', 'truncated_nonempty': 'Trunc.', 'timeout': 'Timeout',
             'crashed_before_checks': 'Crash', 'failed_reference_checks': 'Failed checks',
             'runtime_error': 'Runtime err.', 'wrong_output': 'Wrong out.', 'invalid_tests': 'Bad tests',
             'not_scored': 'Not scored', 'other': 'Other'}
    write_tex(out('11_failure_breakdown.tex'),
              'Outcome of all %d records per model, by cause. Code review has no failing outcome and counts as pass.' % n_all,
              'tab:failures', ['Model'] + [short[c] for c in used],
              [[tex_escape(m)] + [tot[m][c] for c in used] for m in models],
              colspec='l' + 'r' * len(used), star=True, size=r'\footnotesize\setlength{\tabcolsep}{2.6pt}',
              note='Not scored: no result could be produced for the record. Empty: the response reached the token limit and contained no answer. Trunc.: reached the limit with a '
                   'partial answer that then failed. Crash: candidate failed before the reference checks ran. '
                   'No kill: valid tests that detected no mutant. Bad tests: generated tests did not run.')
    write_csv(out('11b_failure_diagnostics.csv'), ['model', 'task', 'category', 'diagnostic', 'exception', 'count'],
              [list(k) + [v] for k, v in sorted(diag.items(), key=lambda kv: (kv[0][0], kv[0][1], -kv[1]))])
    write_csv(out('11c_format_only_mismatches.csv'),
              ['model', 'task', 'output_mismatches', 'mismatch_is_whitespace_or_quotes_only'],
              [[m, t, fmt[m][(t, 'mismatch')], fmt[m][(t, 'format_only')]] for m in models for t in tasks
               if fmt[m][(t, 'mismatch')]])
    token_rows = []
    for i, m in enumerate(models):
        tok = np.concatenate([D.tokens[t][i] for t in tasks])
        tr = np.concatenate([D.trunc[t][i] for t in tasks])
        em = np.concatenate([D.empty[t][i] for t in tasks])
        token_rows.append([m, n_all, int(tr.sum()), '%.4f' % tr.mean(), int(em.sum()), '%.4f' % em.mean(),
                           '%.0f' % np.nanmedian(tok), '%.0f' % np.nanpercentile(tok, 90), '%.0f' % np.nanmax(tok)])
    write_csv(out('12_token_limit.csv'), ['model', 'records', 'hit_token_limit', 'share_hit_token_limit', 'empty_outputs',
                                          'share_empty', 'median_completion_tokens', 'p90_completion_tokens',
                                          'max_completion_tokens'], token_rows)
    S += ['', '## 8. Outcome by cause (all tasks)']
    for m in models:
        S.append('- %-24s %s' % (m, ', '.join('%s %d' % (c, tot[m][c]) for c in used if tot[m][c])))
    S += ['', '## 9. Token limit and empty outputs']
    for r in token_rows:
        S.append('- %-24s hit the token limit on %3d of %d records (%.1f%%); empty output on %3d; median completion %s tokens'
                 % (r[0], r[2], r[1], 100 * float(r[3]), r[4], r[6]))
    S += ['', '## 10. Output mismatches that are formatting only (whitespace or quote characters)']
    for t in tasks:
        a = sum(fmt[m][(t, 'mismatch')] for m in models)
        b = sum(fmt[m][(t, 'format_only')] for m in models)
        if a:
            S.append('- %-16s %d of %d output mismatches across all models (%.1f%%)' % (t, b, a, 100.0 * b / a))

    # ---- 15 scores without the empty outputs (diagnostic only) ---------------------
    tw_tot = float(sum(D.task_w[t] for t in tasks))
    common = {t: ~D.empty[t].any(axis=0) for t in tasks}
    if all(common[t].any() for t in tasks):
        f_common = sum(D.task_w[t] * comps[t][:, common[t]].mean(axis=1) for t in tasks) / tw_tot
    else:
        f_common = np.full(M, np.nan)
    f_own = np.zeros(M)
    for i in range(M):
        f_own[i] = sum(D.task_w[t] * (comps[t][i][~D.empty[t][i]].mean() if (~D.empty[t][i]).any() else 0.0)
                       for t in tasks) / tw_tot
    r_common, r_own = ranks_of(np.nan_to_num(f_common)), ranks_of(f_own)
    rows = [[m, pct(fin[i], 2), int(r_pub[i]), pct(f_own[i], 2), int(r_own[i]), pct(f_common[i], 2), int(r_common[i])]
            for i, m in enumerate(models)]
    write_csv(out('15_scores_without_empty_outputs.csv'),
              ['model', 'published_pct', 'published_rank', 'excluding_own_empty_outputs_pct', 'rank_excluding_own_empty',
               'records_where_no_model_was_empty_pct', 'rank_on_common_records'], rows)
    write_csv(out('15b_common_record_counts.csv'), ['task', 'records', 'records_where_no_model_returned_empty_output'],
              [[t, len(D.ids[t]), int(common[t].sum())] for t in tasks])
    S += ['', '## 11. Diagnostic: scores when empty outputs are set aside (not a replacement ranking)',
          'Records on which no model returned an empty output: '
          + ', '.join('%s %d/%d' % (t, common[t].sum(), len(D.ids[t])) for t in tasks)]
    for r in rows:
        S.append('- %-24s published %s%% (rank %d) | excluding its own empty outputs %s%% (rank %d) | common records %s%% (rank %d)'
                 % tuple(r))

    # ---- 14 correlations between dimensions --------------------------------------
    rows = []
    for t in tasks:
        dims = list(D.dim_w[t])
        for a in range(len(dims)):
            for b in range(a + 1, len(dims)):
                x, y = D.dim[t][dims[a]][~D.empty[t]], D.dim[t][dims[b]][~D.empty[t]]
                if x.std() > 0 and y.std() > 0:
                    rows.append([t, dims[a], dims[b], len(x), '%.3f' % np.corrcoef(x, y)[0, 1]])
                else:
                    rows.append([t, dims[a], dims[b], len(x), 'constant'])
    write_csv(out('14_dimension_correlations.csv'),
              ['task', 'dimension_a', 'dimension_b', 'nonempty_records_all_models', 'pearson_r'], rows)

    S += ['', '## 12. Spread of each dimension across models '
              '(range of model means; share of non-empty records scoring exactly 1.0)']
    for r in spread_rows:
        S.append('- %-16s %-5s weight %.2f  range %.3f (%.3f to %.3f)  at 1.0: %.1f%%'
                 % (r[0], ABBR.get(r[1], r[1]), r[2], float(r[5]), float(r[3]), float(r[4]), 100 * float(r[7])))

    with open(out('SUMMARY.md'), 'w') as f:
        f.write('\n'.join(S) + '\n')

    # ---- figures ---------------------------------------------------------------
    if not args.no_figures:
        try:
            make_figures(D, out, fin, lo, hi, r_pub, sens, main_s, cells, cell_mean, token_rows, token_limit)
        except ImportError:
            print('matplotlib not available: figures skipped')
    print('\n'.join(S))
    print('\nOutputs written to %s' % os.path.abspath(args.out))


# ----------------------------------------------------------------------------- figures
def make_figures(D, out, fin, lo, hi, r_pub, sens, main_s, cells, cell_mean, token_rows, token_limit):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap

    INK, INK2, GRID = '#0b0b0b', '#52514e', '#e3e2dd'
    BLUE, BLUE_LIGHT = '#2a78d6', '#9ec5f4'
    SEQ = ['#f4f8fe', '#cde2fb', '#9ec5f4', '#6da7ec', '#3987e5', '#256abf', '#184f95', '#0d366b']
    plt.rcParams.update({'font.size': 7.5, 'axes.edgecolor': INK2, 'axes.labelcolor': INK, 'xtick.color': INK2,
                         'ytick.color': INK, 'axes.linewidth': 0.6, 'pdf.fonttype': 42, 'font.family': 'DejaVu Sans'})
    models, M = D.models, len(D.models)
    y = np.arange(M)[::-1]

    def clean(ax):
        for s in ('top', 'right', 'left'):
            ax.spines[s].set_visible(False)
        ax.tick_params(axis='y', length=0)
        ax.grid(axis='x', color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)

    def save(fig, name):
        fig.savefig(out(name + '.pdf'), bbox_inches='tight')
        fig.savefig(out(name + '.png'), bbox_inches='tight', dpi=200)
        plt.close(fig)

    # final score with bootstrap interval
    fig, ax = plt.subplots(figsize=(3.4, 2.5))
    ax.hlines(y, 100 * lo, 100 * hi, color=BLUE, linewidth=2, zorder=2)
    ax.plot(100 * fin, y, 'o', color=BLUE, markersize=6.5, markeredgecolor='white', markeredgewidth=1.2, zorder=3)
    for i in range(M):
        ax.text(101.5, y[i], '%.1f' % (100 * fin[i]), va='center', ha='left', color=INK, fontsize=7.5)
    ax.set_yticks(y)
    ax.set_yticklabels(models)
    ax.set_xlim(40, 100)
    ax.set_xlabel('Final composite score (%), with 95% bootstrap interval')
    clean(ax)
    save(fig, 'fig_final_score_ci')

    # rank range under random weights
    fig, ax = plt.subplots(figsize=(3.4, 2.7))
    ul, uh = np.percentile(sens['uniform_random_weights']['rank'], [5, 95], axis=1)
    cl, ch = np.percentile(sens[main_s]['rank'], [5, 95], axis=1)
    ax.hlines(y, ul - 0.12, uh + 0.12, color=BLUE_LIGHT, linewidth=6, zorder=1,
              label='Uniform random weights (5th-95th percentile)')
    ax.hlines(y, cl - 0.12, ch + 0.12, color=BLUE, linewidth=2.2, zorder=2,
              label='Weights near the published profile (5th-95th percentile)')
    ax.plot(r_pub, y, 'o', color=INK, markersize=5.5, markeredgecolor='white', markeredgewidth=1.2, zorder=3,
            label='Published rank')
    ax.set_yticks(y)
    ax.set_yticklabels(models)
    ax.set_xticks(range(1, M + 1))
    ax.set_xlim(0.5, M + 0.5)
    ax.set_xlabel('Rank (1 = best)')
    clean(ax)
    ax.legend(loc='upper center', bbox_to_anchor=(0.3, -0.2), frameon=False, fontsize=6.8, handlelength=1.6, ncol=1)
    save(fig, 'fig_rank_range')

    # dimension heatmap
    cmap = LinearSegmentedColormap.from_list('facets_blue', SEQ)
    fig, ax = plt.subplots(figsize=(7.0, 2.9))
    ax.imshow(cell_mean, cmap=cmap, vmin=0, vmax=1, aspect='auto')
    for i in range(M):
        for j in range(len(cells)):
            v = cell_mean[i, j]
            ax.text(j, i, ('%.2f' % v).replace('0.', '.', 1) if v < 0.995 else '1.0', ha='center', va='center',
                    fontsize=6.6, color='white' if v > 0.62 else INK)
    ax.set_yticks(range(M))
    ax.set_yticklabels(models)
    ax.set_xticks(range(len(cells)))
    ax.set_xticklabels([ABBR.get(d, d) for (t, d) in cells])
    ax.tick_params(length=0)
    ax.xaxis.tick_top()
    for s in ax.spines.values():
        s.set_visible(False)
    pos = 0
    for t in D.tasks:
        k = sum(1 for cc in cells if cc[0] == t)
        ax.text(pos + (k - 1) / 2.0, -1.25, (TASK_LABEL if k >= 4 else TASK_SHORT).get(t, t), ha='center', va='bottom',
                fontsize=7.5 if k >= 3 else 6.6, color=INK)
        if pos > 0:
            ax.axvline(pos - 0.5, color='white', linewidth=3)
        pos += k
    ax.set_xticks(np.arange(-0.5, len(cells), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, M, 1), minor=True)
    ax.grid(which='minor', color='white', linewidth=1.0)
    ax.tick_params(which='minor', length=0)
    save(fig, 'fig_dimension_heatmap')

    # responses that hit the token limit
    order = sorted(range(M), key=lambda i: -float(token_rows[i][3]))
    fig, ax = plt.subplots(figsize=(3.4, 2.4))
    share = np.array([100 * float(token_rows[i][3]) for i in order])
    ax.barh(y, share, height=0.55, color=BLUE)
    for k, i in enumerate(order):
        ax.text(share[k] + 1.0, y[k], '%s of %s' % (token_rows[i][2], token_rows[i][1]), va='center', ha='left',
                fontsize=7, color=INK)
    ax.set_yticks(y)
    ax.set_yticklabels([models[i] for i in order])
    ax.set_xlim(0, max(60, share.max() * 1.35))
    ax.set_xlabel('Responses stopped by the %s-token limit (%%)' % token_limit)
    clean(ax)
    save(fig, 'fig_token_limit')


if __name__ == '__main__':
    main()
