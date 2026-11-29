#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
facets_strict.py -- rescore stored FACETS results under stricter rules.

No model is called and no evaluator is run. The script re-reads the per-record
results the framework stored and applies five rules on top of the original
scoring profile:

  gate          auxiliary dimensions (style, lint, similarity, runtime) are
                multiplied by the task's correctness score, so an output that
                fails the task earns nothing from them
  no_vuln       the vulnerability dimension is removed from the composite
                (weights renormalised within the task)
  values        translation output is compared as values, not as raw text
                ([ 1, 4, 9 ] equals [1, 4, 9]; 12 equals 12.0)
  identity      in bug fixing and refactoring, an output that is the same
                program as the input scores zero
  review_floor  code-review similarity is rescaled per record so that the
                better of two no-effort submissions (a generic review, the
                code pasted back) scores zero and a perfect match scores one

Usage:
    python3 facets_strict.py --runs runs_tok16384 --controls controls --out analysis_outputs_rerun

Requires facets_analysis.py in the same directory, Python >= 3.8 and numpy.
"""
import argparse
import ast
import collections
import json
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facets_analysis as fa  # noqa: E402

RULES = ['gate', 'no_vuln', 'values', 'identity', 'review_floor']
RULES4 = ['gate', 'no_vuln', 'values', 'identity']  # review similarity left on its original scale
RULE_LABEL = {
    'gate': 'Correctness gate', 'no_vuln': 'Security removed', 'values': 'Translation compared as values',
    'identity': 'Unchanged input scores zero', 'review_floor': 'Review rescaled to no-effort floor',
}
IDENTITY_TASKS = ('bug_fixing', 'refactoring')
ROUNDING_RE = re.compile(r'got (1\.0000\d*)')


# ----------------------------------------------------------------------------- value comparison
def _canon(v):
    if isinstance(v, bool):
        return ('bool', v)
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, (list, tuple)):
        return [_canon(x) for x in v]
    if isinstance(v, dict):
        return {str(k): _canon(x) for k, x in v.items()}
    if isinstance(v, (set, frozenset)):
        return ('set', sorted(repr(_canon(x)) for x in v))
    return v


def parse_python_print(s):
    """Value printed by Python, or (False, text) when it is free text."""
    s = str(s).strip()
    try:
        return True, _canon(ast.literal_eval(s))
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        return False, s


def parse_js_print(s):
    """Value printed by Node's console.log, or (False, text) when it is free text."""
    s = str(s).strip()
    try:
        return True, _canon(json.loads(s))
    except ValueError:
        pass
    t = re.sub(r'([{,]\s*)([A-Za-z_$][\w$]*)\s*:', r'\1"\2":', s)  # { cat: 3 } -> { "cat": 3 }
    t = re.sub(r'\btrue\b', 'True', t)
    t = re.sub(r'\bfalse\b', 'False', t)
    t = re.sub(r'\b(null|undefined)\b', 'None', t)
    try:
        return True, _canon(ast.literal_eval(t))
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        return False, s


def output_mismatch(rec, dim='functional_correctness'):
    """(expected, generated) when the record failed only because printed output differed, else None."""
    core = (rec.get('details') or {}).get(dim)
    if not isinstance(core, dict):
        return None
    dd = core.get('details') if isinstance(core.get('details'), dict) else {}
    if dd.get('match') is not False or dd.get('expected_output') is None or dd.get('generated_output') is None:
        return None
    ex = dd.get('generated_execution') if isinstance(dd.get('generated_execution'), dict) else {}
    if ex.get('timed_out') or ex.get('exit_code') not in (0, None):
        return None
    return str(dd['expected_output']), str(dd['generated_output'])


def same_value(expected, generated):
    ok_e, ve = parse_python_print(expected)
    ok_g, vg = parse_js_print(generated)
    if ok_e and ok_g:
        return ve == vg
    if not ok_e and not ok_g:
        return ve == vg
    return False


def whitespace_only(expected, generated):
    def norm(s):
        return re.sub(r'\s+', '', str(s)).replace("'", '"')
    return norm(expected) == norm(generated)


# ----------------------------------------------------------------------------- identity
def same_program(a, b):
    if not a or not b:
        return False
    try:
        return ast.dump(ast.parse(a)) == ast.dump(ast.parse(b))
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return re.sub(r'\s+', '', a) == re.sub(r'\s+', '', b)


def candidate_text(rec):
    return rec.get('extracted_candidate') or rec.get('raw_response_text') or ''


# ----------------------------------------------------------------------------- loading
def load_control(path):
    recs = {}
    with open(os.path.join(path, 'results.jsonl')) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if int(r.get('sample_index') or 0) == 0:
                recs[(r['task'], str(r['record_id']))] = r
    return recs


def repair_rounding(recs):
    """A similarity of 1.0000001 is rejected by the evaluator; its true value is 1."""
    n = 0
    for r in recs.values():
        if r.get('status') != 'error':
            continue
        fixed = False
        for d in (r.get('details') or {}).values():
            if isinstance(d, dict) and d.get('status') != 'ok':
                msg = str((d.get('details') or {}).get('error') or '')
                mt = ROUNDING_RE.search(msg)
                if mt and abs(float(mt.group(1)) - 1.0) < 1e-5:
                    d['score'], d['status'] = 1.0, 'ok'
                    fixed = True
        if fixed:
            r['status'] = 'passed'
            n += 1
    return n


def is_unscored(rec):
    return bool(rec.get('_placeholder')) or rec.get('status') == 'error'


class Context(object):
    def __init__(self, dim_w, inputs, floor):
        self.dim_w, self.inputs, self.floor = dim_w, inputs, floor


def score_record(rec, task, rid, ctx, rules, unscored_value=0.0):
    """Composite of one record under a set of rules."""
    if is_unscored(rec) and (unscored_value > 0 or rec.get('_placeholder')):
        return unscored_value  # lower bound for an errored record: whatever dimensions were scored
    w = dict(ctx.dim_w[task])
    if 'no_vuln' in rules and len(w) > 1:
        w.pop('vulnerabilities', None)
    core = fa.CORE[task]
    s = {d: fa.dim_score(rec, d) for d in w}
    if 'values' in rules and task == 'translation':
        mm = output_mismatch(rec)
        if mm is not None and same_value(*mm):
            s[core] = 1.0
    if 'review_floor' in rules and task == 'code_review':
        f = ctx.floor.get(rid)
        if f is not None and f < 1.0:
            s[core] = max(0.0, (s[core] - f) / (1.0 - f))
    if 'identity' in rules and task in IDENTITY_TASKS:
        if same_program(candidate_text(rec), ctx.inputs.get((task, rid), '')):
            return 0.0
    tot = sum(w.values())
    if 'gate' in rules and len(w) > 1:
        return s[core] * (w[core] + sum(w[d] * s[d] for d in w if d != core)) / tot
    return sum(w[d] * s[d] for d in w) / tot


def comps_for(D, ctx, rules, unscored_value=0.0):
    out = {}
    for t in D.tasks:
        a = np.zeros((len(D.models), len(D.ids[t])))
        for i, m in enumerate(D.models):
            for j, rid in enumerate(D.ids[t]):
                a[i, j] = score_record(D.runs[m]['records'][(t, rid)], t, rid, ctx, rules, unscored_value)
        out[t] = a
    return out


def rng_text(lo, hi, nd=1):
    f = '%.' + str(nd) + 'f'
    return (f % lo) if abs(hi - lo) < 0.5 * 10 ** (-nd) else (f % lo) + '--' + (f % hi)


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--runs', required=True, help='directory holding one sub-directory per model run')
    ap.add_argument('--controls', required=True, help='directory holding control-echo, control-generic_review, ...')
    ap.add_argument('--out', required=True)
    ap.add_argument('--bootstrap', type=int, default=10000)
    ap.add_argument('--seed', type=int, default=20261111)
    ap.add_argument('--no-figures', action='store_true')
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    def out(name):
        return os.path.join(args.out, name)

    D = fa.build(fa.load_runs(args.runs))
    models, tasks, M = D.models, D.tasks, len(D.models)

    controls = {}
    for name in sorted(os.listdir(args.controls)):
        p = os.path.join(args.controls, name)
        if os.path.isdir(p) and os.path.exists(os.path.join(p, 'results.jsonl')):
            controls[name.replace('control-', '')] = load_control(p)
    for need in ('echo', 'generic_review'):
        if need not in controls:
            sys.exit('control "%s" not found under %s' % (need, args.controls))
    notes = []
    for c, recs in controls.items():
        n = repair_rounding(recs)
        if n:
            notes.append('%s control: %d record(s) rejected for a similarity of 1.0000001 were counted as 1.0.' % (c, n))

    echo, generic = controls['echo'], controls['generic_review']
    inputs = {k: (r.get('raw_response_text') or candidate_text(r)) for k, r in echo.items() if k[0] in IDENTITY_TASKS}
    floor, floor_generic = {}, {}
    for (t, rid), r in generic.items():
        if t != 'code_review':
            continue
        g = fa.dim_score(r, 'reference_review_similarity')
        e = fa.dim_score(echo[(t, rid)], 'reference_review_similarity') if (t, rid) in echo else 0.0
        floor[rid], floor_generic[rid] = max(g, e), g
    ctx = Context(D.dim_w, inputs, floor)
    ctx_generic = Context(D.dim_w, inputs, floor_generic)

    # ---- regression: the per-record scorer with no rules must equal the stored composite
    base = comps_for(D, ctx, ())
    worst = 0.0
    for t in tasks:
        worst = max(worst, float(np.nanmax(np.abs(np.where(np.isnan(D.stored[t]), base[t], D.stored[t]) - base[t]))))
    ref = fa.composites(D)
    worst = max(worst, max(float(np.max(np.abs(ref[t] - base[t]))) for t in tasks))
    if worst > 1e-9:
        sys.exit('Regression check failed: record composites differ from the stored ones by up to %.3g' % worst)

    sets = collections.OrderedDict()
    sets['original'] = base
    for r in RULES:
        sets[r] = comps_for(D, ctx, (r,))
    sets['strict'] = comps_for(D, ctx, RULES)
    sets['strict4'] = comps_for(D, ctx, RULES4)
    sets['strict_generic_floor'] = comps_for(D, ctx_generic, RULES)
    upper = {'original': comps_for(D, ctx, (), 1.0), 'strict': comps_for(D, ctx, RULES, 1.0),
             'strict4': comps_for(D, ctx, RULES4, 1.0)}
    fin = {k: fa.final_scores(D, v) for k, v in sets.items()}
    fin_up = {k: fa.final_scores(D, v) for k, v in upper.items()}
    rank = {k: fa.ranks_of(v) for k, v in fin.items()}
    tau = {k: fa.kendall_tau(fin['original'], v) for k, v in fin.items()}
    n_unscored = [int(sum(D.unscored[t][i].sum() for t in tasks)) for i in range(M)]

    # ---- bootstrap (paired: same resampled records for every model and both scorings)
    rng = np.random.default_rng(args.seed)
    overlap, overlap_note = fa.humaneval_overlap(D)
    boot, _ = fa.bootstrap(D, collections.OrderedDict([('original', sets['original']), ('strict', sets['strict']),
                                                       ('strict4', sets['strict4']),
                                                       ('original_up', upper['original']),
                                                       ('strict_up', upper['strict']),
                                                       ('strict4_up', upper['strict4'])]),
                           args.bootstrap, rng, overlap)
    ci = {}
    for k in ('original', 'strict', 'strict4'):
        ci[k] = (np.percentile(boot[k], 2.5, axis=1), np.percentile(boot[k + '_up'], 97.5, axis=1))
    boot_tau = fa.kendall_tau_draws(fin['strict'], boot['strict'])
    order_s = list(np.argsort(-fin['strict'], kind='stable'))
    order_o = list(np.argsort(-fin['original'], kind='stable'))

    def pair_probs(key, order):
        res = []
        for a, b in zip(order[:-1], order[1:]):
            res.append((models[a], models[b], float((boot[key][a] > boot[key][b]).mean())))
        return res

    order_4 = list(np.argsort(-fin['strict4'], kind='stable'))
    pp_s, pp_o, pp_4 = pair_probs('strict', order_s), pair_probs('original', order_o), pair_probs('strict4', order_4)
    boot_tau4 = fa.kendall_tau_draws(fin['strict4'], boot['strict4'])

    # ---- 19 main table
    rows = []
    for i in order_4:
        rows.append([models[i],
                     rng_text(100 * fin['original'][i], 100 * fin_up['original'][i], 2),
                     int(rank['original'][i]),
                     rng_text(100 * fin['strict'][i], 100 * fin_up['strict'][i], 2),
                     '%.2f' % (100 * ci['strict'][0][i]), '%.2f' % (100 * ci['strict'][1][i]),
                     int(rank['strict'][i]),
                     '%+.2f' % (100 * (fin['strict'][i] - fin['original'][i])), n_unscored[i],
                     rng_text(100 * fin['strict4'][i], 100 * fin_up['strict4'][i], 2),
                     '%.2f' % (100 * ci['strict4'][0][i]), '%.2f' % (100 * ci['strict4'][1][i]),
                     int(rank['strict4'][i])])
    fa.write_csv(out('19_strict_scores.csv'),
                 ['model', 'original_final', 'original_rank', 'strict_final', 'strict_ci_low', 'strict_ci_high',
                  'strict_rank', 'change', 'records_not_scored', 'strict_review_unscaled_final',
                  'strict_review_unscaled_ci_low', 'strict_review_unscaled_ci_high', 'strict_review_unscaled_rank'],
                 rows)
    tex_rows = [[fa.tex_escape(r[0]), rng_text(*[float(x) for x in (r[1].split('--') * 2)[:2]]), r[2],
                 rng_text(*[float(x) for x in (r[9].split('--') * 2)[:2]]),
                 '[%.1f, %.1f]' % (float(r[10]), float(r[11])), r[12],
                 rng_text(*[float(x) for x in (r[3].split('--') * 2)[:2]]),
                 '[%.1f, %.1f]' % (float(r[4]), float(r[5])), r[6]] for r in rows]
    fa.write_tex(out('19_strict_scores.tex'),
                 'Final score under the original scoring profile and under strict scoring: correctness gate, no '
                 'security dimension, value-based translation check, and zero for an unchanged input. The last three '
                 'columns also rescale code-review similarity to the no-effort floor. '
                 r'Kendall $\tau$ against the original ranking: %.2f and %.2f.' % (tau['strict4'], tau['strict']),
                 'tab:strict', ['Model', 'Original', 'Rank', 'Strict', r'95\% interval', 'Rank',
                                'Strict + review floor', r'95\% interval', 'Rank'], tex_rows,
                 colspec='lrrrcrrcr', star=True, size=r'\footnotesize',
                 note='A range is given where records could not be scored; its ends count those records as zero '
                      'and as full marks. Intervals: paired bootstrap, %d resamples.' % args.bootstrap)

    # ---- 19b by task
    rows = []
    for i in order_s:
        for t in tasks:
            rows.append([models[i], t, '%.2f' % (100 * sets['original'][t][i].mean()),
                         '%.2f' % (100 * sets['strict'][t][i].mean()),
                         '%+.2f' % (100 * (sets['strict'][t][i].mean() - sets['original'][t][i].mean()))])
    fa.write_csv(out('19b_strict_by_task.csv'), ['model', 'task', 'original', 'strict', 'change'], rows)

    # ---- 19c one rule at a time
    keys = ['original'] + RULES + ['strict4', 'strict', 'strict_generic_floor']
    rows = [[models[i]] + ['%.2f' % (100 * fin[k][i]) for k in keys] for i in order_s]
    rows.append(['kendall_tau_vs_original'] + ['%.3f' % tau[k] for k in keys])
    fa.write_csv(out('19c_strict_rules.csv'), ['model'] + keys, rows)

    # ---- 19d audit of output mismatches
    rows, counts = [], collections.Counter()
    for t in ('translation', 'bug_fixing', 'refactoring'):
        if t not in tasks:
            continue
        for i, m in enumerate(models):
            for rid in D.ids[t]:
                mm = output_mismatch(D.runs[m]['records'][(t, rid)])
                clean_exit = mm is not None
                if mm is None:
                    core = (D.runs[m]['records'][(t, rid)].get('details') or {}).get('functional_correctness')
                    dd = (core or {}).get('details') if isinstance(core, dict) else None
                    if not (isinstance(dd, dict) and dd.get('match') is False):
                        continue
                    mm = (str(dd.get('expected_output')), str(dd.get('generated_output')))
                sv = clean_exit and same_value(*mm)
                ws = clean_exit and whitespace_only(*mm)
                counts[(t, 'mismatches')] += 1
                counts[(t, 'same_value')] += int(sv)
                counts[(t, 'whitespace_only')] += int(ws)
                rows.append([t, m, rid, mm[0], mm[1].rstrip('\n'), 'yes' if ws else 'no', 'yes' if sv else 'no',
                             'yes' if (sv and t == 'translation') else 'no'])
    fa.write_csv(out('19d_output_recheck.csv'),
                 ['task', 'model', 'record', 'expected_output', 'generated_output', 'differs_in_whitespace_only',
                  'same_value', 'counted_correct_under_strict'], rows)

    # ---- identity counts
    ident = collections.Counter()
    for t in IDENTITY_TASKS:
        if t not in tasks:
            continue
        for i, m in enumerate(models):
            for rid in D.ids[t]:
                r = D.runs[m]['records'][(t, rid)]
                if not is_unscored(r) and same_program(candidate_text(r), inputs.get((t, rid), '')):
                    ident[(t, m)] += 1
    echo_pass = {t: [rid for (tt, rid), r in sorted(echo.items(), key=lambda kv: fa.rid_key(kv[0][1]))
                     if tt == t and fa.dim_score(r, 'functional_correctness') >= 1.0] for t in IDENTITY_TASKS}

    # ---- 19e controls
    task_ids = {t: D.ids[t] for t in tasks}
    crow, cfinal = [], {}
    for c in sorted(controls):
        recs = controls[c]
        covered, vals = [], {}
        for t in tasks:
            ids = [rid for rid in task_ids[t] if (t, rid) in recs]
            if not ids:
                continue
            o = np.array([score_record(recs[(t, rid)], t, rid, ctx, ()) for rid in ids])
            s = np.array([score_record(recs[(t, rid)], t, rid, ctx, RULES) for rid in ids])
            sg = np.array([score_record(recs[(t, rid)], t, rid, ctx, RULES4) for rid in ids])
            complete = len(ids) == len(task_ids[t])
            # control records missing from a task count as zero, as for a model
            n = len(task_ids[t])
            vals[t] = (o.sum() / n, s.sum() / n, sg.sum() / n)
            covered.append(t)
            o_models = sets['original'][t].mean(axis=1)
            s_models = sets['strict'][t].mean(axis=1)
            s4_models = sets['strict4'][t].mean(axis=1)
            crow.append([c, t, len(ids), '%.2f' % (100 * vals[t][0]), '%.2f' % (100 * vals[t][1]),
                         '%.2f' % (100 * vals[t][2]),
                         int((o_models < vals[t][0]).sum()), int((s_models < vals[t][1]).sum()),
                         '' if complete else 'partial', int((s4_models < vals[t][2]).sum())])
        if len(covered) == len(tasks):
            tw = sum(D.task_w[t] for t in tasks)
            cfinal[c] = tuple(sum(D.task_w[t] * vals[t][k] for t in tasks) / tw for k in range(3))
            crow.append([c, 'FINAL', '', '%.2f' % (100 * cfinal[c][0]), '%.2f' % (100 * cfinal[c][1]),
                         '%.2f' % (100 * cfinal[c][2]),
                         int((fin['original'] < cfinal[c][0]).sum()), int((fin['strict'] < cfinal[c][1]).sum()), '',
                         int((fin['strict4'] < cfinal[c][2]).sum())])
    fa.write_csv(out('19e_controls_strict.csv'),
                 ['control', 'task', 'records', 'original', 'strict', 'strict_review_unscaled',
                  'models_below_original', 'models_below_strict', 'note', 'models_below_strict_review_unscaled'], crow)
    cname = {'echo': 'Input returned unchanged', 'fixed_output': 'Prints the expected output',
             'generic_review': 'Generic review', 'reference': 'Reference answer'}
    tex_rows = []
    last = None
    for r in crow:
        if last is not None and r[0] != last:
            tex_rows.append('MIDRULE')
        last = r[0]
        tlabel = 'All tasks (final)' if r[1] == 'FINAL' else fa.TASK_LABEL.get(r[1], r[1])
        tex_rows.append([cname.get(r[0], fa.tex_escape(r[0])), tlabel, '%.1f' % float(r[3]), '%.1f' % float(r[5]),
                         '%.1f' % float(r[4]), '%d of %d' % (r[6], M), '%d of %d' % (r[9], M),
                         '%d of %d' % (r[7], M)])
    fa.write_tex(out('19e_controls_strict.tex'),
                 'Control submissions under the original scoring, strict scoring, and strict scoring with the '
                 'code-review floor (+RF). The last three columns count the models that score below the control.',
                 'tab:controlsstrict',
                 ['Control', 'Task', 'Original', 'Strict', 'Strict +RF', 'Below (orig.)', 'Below (strict)',
                  'Below (+RF)'], tex_rows,
                 colspec='llrrrrrr', star=True, size=r'\footnotesize')

    # ---- 19f pairwise under strict
    P = (boot['strict'][:, None, :] > boot['strict'][None, :, :]).mean(axis=2)
    fa.write_csv(out('19f_pairwise_prob_strict.csv'), ['row_beats_col'] + [models[i] for i in order_s],
                 [[models[a]] + ['' if a == b else '%.3f' % P[a, b] for b in order_s] for a in order_s])

    # ---- summary
    S = ['# Strict scoring', '',
         'Rules applied together: ' + '; '.join(RULE_LABEL[r] for r in RULES) + '.',
         'Regression check: with no rule applied the scorer reproduces every stored record composite (max diff %.1e).'
         % worst, overlap_note.capitalize() + '.']
    S += notes
    S += ['', '## Final scores (percent), all five rules',
          '%-24s %-13s %4s   %-13s %-16s %4s %8s' % ('model', 'original', 'rank', 'strict', '95% interval', 'rank',
                                                    'change')]
    for i in order_s:
        S.append('%-24s %-13s %4d   %-13s [%5.2f, %5.2f]   %4d %+8.2f'
                 % (models[i], rng_text(100 * fin['original'][i], 100 * fin_up['original'][i], 2),
                    rank['original'][i], rng_text(100 * fin['strict'][i], 100 * fin_up['strict'][i], 2),
                    100 * ci['strict'][0][i], 100 * ci['strict'][1][i], rank['strict'][i],
                    100 * (fin['strict'][i] - fin['original'][i])))
    S += ['', '## Strict without the review rule (four rules; review similarity on its original scale)',
          '%-24s %-13s %-16s %4s %8s' % ('model', 'strict-4', '95% interval', 'rank', 'change')]
    for i in order_4:
        S.append('%-24s %-13s [%5.2f, %5.2f]   %4d %+8.2f'
                 % (models[i], rng_text(100 * fin['strict4'][i], 100 * fin_up['strict4'][i], 2),
                    100 * ci['strict4'][0][i], 100 * ci['strict4'][1][i], rank['strict4'][i],
                    100 * (fin['strict4'][i] - fin['original'][i])))
    S += ['Kendall tau vs original: %.3f. Ranking reproduced exactly in %.1f%% of resamples.'
          % (tau['strict4'], 100 * float((boot_tau4 >= 1 - 1e-12).mean())),
          'Adjacent pairs: ' + '; '.join('%s > %s %.3f' % p for p in pp_4)]
    S += ['', 'Kendall tau, original vs strict ranking: %.3f.' % tau['strict'],
          'Strict ranking reproduced exactly in %.1f%% of bootstrap resamples; median tau %.3f.'
          % (100 * float((boot_tau >= 1 - 1e-12).mean()), float(np.median(boot_tau))),
          '', '## Adjacent pairs: probability the higher-ranked model really is higher',
          'Strict:   ' + '; '.join('%s > %s %.3f' % p for p in pp_s),
          'Original: ' + '; '.join('%s > %s %.3f' % p for p in pp_o),
          '', '## One rule at a time (final score, percent; last row Kendall tau vs original)',
          '%-24s ' % 'model' + ' '.join('%12s' % k[:12] for k in ['original'] + RULES + ['strict4', 'strict'])]
    for i in order_s:
        S.append('%-24s ' % models[i] + ' '.join('%12.2f' % (100 * fin[k][i])
                                                 for k in ['original'] + RULES + ['strict4', 'strict']))
    S.append('%-24s ' % 'tau vs original' + ' '.join('%12.3f' % tau[k] for k in ['original'] + RULES + ['strict4', 'strict']))
    S += ['', '## Task means under strict scoring (percent)',
          '%-24s ' % 'model' + ' '.join('%12s' % fa.TASK_SHORT[t] for t in tasks)]
    for i in order_s:
        S.append('%-24s ' % models[i] + ' '.join('%12.1f' % (100 * sets['strict'][t][i].mean()) for t in tasks))
    S += ['', '## Translation output re-check']
    for t in ('translation', 'bug_fixing', 'refactoring'):
        if counts[(t, 'mismatches')]:
            S.append('%s: %d output mismatches; %d differ in whitespace or quote style only; %d print the same value.'
                     % (t, counts[(t, 'mismatches')], counts[(t, 'whitespace_only')], counts[(t, 'same_value')]))
    S += ['Only translation mismatches are re-credited. See 19d_output_recheck.csv for every case.',
          '', '## Unchanged input',
          'Model outputs identical to the input (same syntax tree): %s.'
          % (', '.join('%s %s %d' % (m, t, n) for (t, m), n in sorted(ident.items())) or 'none'),
          'Records where the unchanged input passes the correctness check: bug fixing %d of %d (%s); refactoring %d of %d.'
          % (len(echo_pass['bug_fixing']), len(D.ids['bug_fixing']), ', '.join(echo_pass['bug_fixing']),
             len(echo_pass['refactoring']), len(D.ids['refactoring'])),
          '', '## Code review floor',
          'Mean similarity of the generic review %.3f; of the code pasted back as a review %.3f; per-record floor (the '
          'higher of the two) %.3f.' % (float(np.mean(list(floor_generic.values()))),
                                        float(np.mean([fa.dim_score(echo[('code_review', r)], 'reference_review_similarity')
                                                       for r in floor])),
                                        float(np.mean(list(floor.values())))),
          'Model review means: original %s; strict %s; strict with the generic review alone as floor %s.'
          % (', '.join('%.1f' % (100 * sets['original']['code_review'][i].mean()) for i in order_s),
             ', '.join('%.1f' % (100 * sets['strict']['code_review'][i].mean()) for i in order_s),
             ', '.join('%.1f' % (100 * sets['strict_generic_floor']['code_review'][i].mean()) for i in order_s)),
          'Kendall tau vs original when only the generic review is the floor: %.3f.' % tau['strict_generic_floor'],
          '', '## Controls (percent): original -> strict',]
    for r in crow:
        S.append('%-15s %-16s %7s -> %7s (review unscaled %7s)   models below: %s -> %s %s'
                 % (r[0], r[1], r[3], r[4], r[5], r[6], r[7], r[8]))
    open(out('19_strict_summary.md'), 'w').write('\n'.join(S) + '\n')
    print('\n'.join(S))

    if args.no_figures:
        return
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        return
    INK, INK2, GRID, BLUE, BLUE_LIGHT = '#0b0b0b', '#52514e', '#e3e2dd', '#184f95', '#9ec5f4'
    plt.rcParams.update({'font.size': 7.5, 'axes.edgecolor': INK2, 'axes.labelcolor': INK, 'xtick.color': INK2,
                         'ytick.color': INK, 'axes.linewidth': 0.6, 'pdf.fonttype': 42, 'font.family': 'DejaVu Sans'})
    BLUE_MID = '#2a78d6'
    names = [models[i] for i in order_4]
    series = [('Original', 'original', BLUE_LIGHT), ('Strict', 'strict4', BLUE_MID),
              ('Strict + review floor', 'strict', BLUE)]
    vals = {k: [100 * fin[k][i] for i in order_4] for _lab, k, _c in series}
    if 'echo' in cfinal:
        names.append('input returned\nunchanged')
        vals['original'].append(100 * cfinal['echo'][0])
        vals['strict4'].append(100 * cfinal['echo'][2])
        vals['strict'].append(100 * cfinal['echo'][1])
    fig, ax = plt.subplots(figsize=(3.4, 3.0))
    y = np.arange(len(names))[::-1].astype(float)
    if 'echo' in cfinal:
        y[-1] -= 0.5
        ax.axhline(y[-1] + 0.75, color=GRID, linewidth=0.6)
    for k in range(len(names)):
        row = [vals[key][k] for _lab, key, _c in series]
        ax.plot([min(row), max(row)], [y[k], y[k]], color=GRID, linewidth=2.2, zorder=1)
        for z, (lab, key, col) in enumerate(series):
            ax.plot(vals[key][k], y[k], 'o', color=col, markersize=6.5, markeredgecolor='white', markeredgewidth=1.1,
                    zorder=2 + z, label=lab if k == 0 else None)
    ax.set_yticks(y)
    ax.set_yticklabels(names)
    ax.set_xlim(-2, 100)
    ax.set_xlabel('Final composite score (%)')
    for sp in ('top', 'right', 'left'):
        ax.spines[sp].set_visible(False)
    ax.tick_params(axis='y', length=0)
    ax.grid(axis='x', color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.legend(loc='upper center', bbox_to_anchor=(0.35, -0.17), frameon=False, fontsize=7, ncol=3, handlelength=1.0,
              columnspacing=1.0, handletextpad=0.3)
    fig.savefig(out('fig_strict_scoring.pdf'), bbox_inches='tight')
    fig.savefig(out('fig_strict_scoring.png'), bbox_inches='tight', dpi=200)
    plt.close(fig)


if __name__ == '__main__':
    main()
