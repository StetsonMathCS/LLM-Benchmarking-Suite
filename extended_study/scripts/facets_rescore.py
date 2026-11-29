#!/usr/bin/env python3
"""facets_rescore.py -- re-score the stored translation responses under corrected checks.

No model is run. The saved responses are evaluated under four conditions:

  original     the scores the evaluated version produced (audit baseline)
  js_checks    linting and vulnerabilities recomputed with a configured ESLint
  value_match  functional correctness accepts output that prints the same value in another form
  both         the two changes together

The JavaScript checks follow the evaluator's regression formulas with the stored counts of the
Python original (pylint and bandit) and new counts for the generated JavaScript:
  linting          messages of ESLint's recommended rule set (parse errors included)
  vulnerabilities  messages of eslint-plugin-security's recommended rule set

    python3 facets_rescore.py --runs runs_tok16384 --controls controls \
        --eslint-env eslint_env --out analysis_outputs_rescore
"""
import argparse
import collections
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facets_analysis as fa  # noqa: E402
import facets_strict as fs    # noqa: E402

T = 'translation'
CONFIG = """// Written by facets_rescore.py. Rule sets used for the re-scoring of the JavaScript static checks.
import js from "@eslint/js";
import globals from "globals";
import security from "eslint-plugin-security";

const sourceType = process.env.FACETS_SOURCE_TYPE || "commonjs";

export default [
  js.configs.recommended,
  security.configs.recommended,
  { languageOptions: { ecmaVersion: "latest", sourceType, globals: { ...globals.node } } },
];
"""
CONDITIONS = ['original', 'js_checks', 'value_match', 'both']


def run_eslint(env, workdir, source_type):
    cfg = os.path.join(env, 'facets_eslint.config.mjs')
    cmd = ['node', os.path.join(env, 'node_modules', 'eslint', 'bin', 'eslint.js'), '-c', cfg,
           '--no-inline-config', '--no-warn-ignored', '--format', 'json', '.']
    p = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True, env=dict(os.environ, FACETS_SOURCE_TYPE=source_type))
    if p.returncode not in (0, 1):
        sys.exit('eslint failed (exit %d): %s' % (p.returncode, (p.stderr or p.stdout)[:800]))
    return {os.path.relpath(f['filePath'], os.path.realpath(workdir)): f['messages'] for f in json.loads(p.stdout)}


def lint_all(env, items):
    """items: dict key -> JavaScript source. Returns key -> (lint count, security count, parse error?, rule ids)."""
    work = tempfile.mkdtemp(prefix='facets_eslint_')
    try:
        names = {}
        for n, (key, code) in enumerate(sorted(items.items())):
            names['f%05d.js' % n] = key
            with open(os.path.join(work, 'f%05d.js' % n), 'w', encoding='utf-8') as f:
                f.write(code if code.endswith('\n') else code + '\n')
        res = run_eslint(env, work, 'commonjs')
        fatal = [fn for fn, msgs in res.items() if any(m.get('fatal') for m in msgs)]
        if fatal:                                   # a file with import/export syntax parses only as a module
            keep = tempfile.mkdtemp(prefix='facets_eslint_m_')
            try:
                for fn in fatal:
                    shutil.copy(os.path.join(work, fn), os.path.join(keep, fn))
                res2 = run_eslint(env, keep, 'module')
                for fn, msgs in res2.items():
                    if not any(m.get('fatal') for m in msgs):
                        res[fn] = msgs
            finally:
                shutil.rmtree(keep, ignore_errors=True)
        out = {}
        for fn, key in names.items():
            msgs = res.get(fn, [])
            sec = [m for m in msgs if str(m.get('ruleId') or '').startswith('security/')]
            oth = [m for m in msgs if not str(m.get('ruleId') or '').startswith('security/')]
            out[key] = (len(oth), len(sec), any(m.get('fatal') for m in msgs),
                        [str(m.get('ruleId') or 'parse-error') for m in msgs])
        return out
    finally:
        shutil.rmtree(work, ignore_errors=True)


def lint_score(o, g):
    return 1.0 if g <= o else max(0.0, 1.0 - (g - o) / max(o, 1))


def vuln_score(o, g):
    return 1.0 if g <= o else max(0.0, 1.0 - (g - o) / max(g, 1))


def stored_count(rec, dim, key):
    d = ((rec.get('details') or {}).get(dim) or {}).get('details') or {}
    return int(d.get(key) or 0)


def rescored_dims(rec, lint):
    """Translation dimension scores of one record under the changed checks (None = keep the stored score)."""
    out = {}
    det = rec.get('details') or {}
    ok = lambda d: isinstance(det.get(d), dict) and det[d].get('status') == 'ok'
    if lint is not None and ok('linting') and ok('vulnerabilities'):
        out['linting'] = lint_score(stored_count(rec, 'linting', 'original_violations'), lint[0])
        out['vulnerabilities'] = vuln_score(stored_count(rec, 'vulnerabilities', 'original_vulnerabilities'), lint[1])
    mm = fs.output_mismatch(rec)
    if mm is not None and fs.same_value(*mm):
        out['functional_correctness'] = 1.0
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--runs', required=True)
    ap.add_argument('--controls')
    ap.add_argument('--eslint-env', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--bootstrap', type=int, default=10000)
    ap.add_argument('--seed', type=int, default=20261111)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    env = os.path.abspath(a.eslint_env)
    with open(os.path.join(env, 'facets_eslint.config.mjs'), 'w') as f:
        f.write(CONFIG)
    versions = {p: json.load(open(os.path.join(env, 'node_modules', p, 'package.json')))['version']
                for p in ('eslint', '@eslint/js', 'eslint-plugin-security', 'globals')}
    versions['node'] = subprocess.run(['node', '--version'], capture_output=True, text=True).stdout.strip()

    runs = fa.load_runs(a.runs)
    D = fa.build(runs)
    M, ids = D.models, D.ids[T]
    w = D.dim_w[T]

    # ---------------------------------------------------------------- lint every stored translation
    items = {}
    for m in M:
        for rid in ids:
            code = runs[m]['records'][(T, rid)].get('extracted_candidate')
            if isinstance(code, str) and code.strip():
                items[(m, rid)] = code
    lint = lint_all(env, items)

    # ---------------------------------------------------------------- the four conditions
    dims = {c: {d: D.dim[T][d].copy() for d in w} for c in CONDITIONS}
    rows, rules = [], collections.Counter()
    for i, m in enumerate(M):
        for j, rid in enumerate(ids):
            rec = runs[m]['records'][(T, rid)]
            new = rescored_dims(rec, lint.get((m, rid)))
            for d in ('linting', 'vulnerabilities'):
                if d in new:
                    dims['js_checks'][d][i, j] = dims['both'][d][i, j] = new[d]
            if 'functional_correctness' in new:
                dims['value_match']['functional_correctness'][i, j] = dims['both']['functional_correctness'][i, j] = 1.0
            ln = lint.get((m, rid))
            if ln:
                rules.update(ln[3])
            rows.append([m, rid, stored_count(rec, 'linting', 'original_violations'), ln[0] if ln else '',
                         stored_count(rec, 'vulnerabilities', 'original_vulnerabilities'), ln[1] if ln else '',
                         'yes' if ln and ln[2] else 'no',
                         '%.3f' % dims['both']['linting'][i, j], '%.3f' % dims['both']['vulnerabilities'][i, j],
                         '%.0f' % D.dim[T]['functional_correctness'][i, j],
                         '%.0f' % dims['both']['functional_correctness'][i, j], ' '.join(ln[3]) if ln else ''])
    fa.write_csv(os.path.join(a.out, '22d_rescore_records.csv'),
                 ['model', 'record', 'python_lint_count', 'js_lint_count', 'python_security_count', 'js_security_count',
                  'js_parse_error', 'lint_score_rescored', 'vuln_score_rescored', 'fc_original', 'fc_value_match', 'eslint_rules'], rows)

    base = fa.composites(D)
    comps = collections.OrderedDict()
    for c in CONDITIONS:
        cc = dict(base)
        cc[T] = sum(w[d] * dims[c][d] for d in w) / sum(w.values())
        comps[c] = cc
    assert np.allclose(comps['original'][T], base[T])
    fin = {c: fa.final_scores(D, comps[c]) for c in CONDITIONS}
    rank = {c: fa.ranks_of(fin[c]) for c in CONDITIONS}
    fa.write_csv(os.path.join(a.out, '22_rescore_scores.csv'),
                 ['model'] + [x for c in CONDITIONS for x in (c + '_translation_pct', c + '_final_pct', c + '_rank')],
                 [[m] + [x for c in CONDITIONS for x in ('%.2f' % (100 * comps[c][T][i].mean()), '%.2f' % (100 * fin[c][i]),
                                                          int(rank[c][i]))] for i, m in enumerate(M)])

    # ---------------------------------------------------------------- paired uncertainty, same resamples for all conditions
    rng = np.random.default_rng(a.seed)
    overlap, _note = fa.humaneval_overlap(D)
    boot, _ = fa.bootstrap(D, comps, a.bootstrap, rng, overlap)
    prow = []
    for i in range(len(M) - 1):
        r = [M[i], M[i + 1]]
        for c in CONDITIONS:
            d = 100 * (boot[c][i] - boot[c][i + 1])
            lo, hi = np.percentile(d, [2.5, 97.5])
            r += ['%.2f' % (100 * (fin[c][i] - fin[c][i + 1])), '%.2f' % lo, '%.2f' % hi, 'no' if lo <= 0 <= hi else 'yes']
        prow.append(r)
    fa.write_csv(os.path.join(a.out, '22b_rescore_paired_differences.csv'),
                 ['higher_model_original_order', 'lower_model'] +
                 [x for c in CONDITIONS for x in (c + '_diff', c + '_ci95_low', c + '_ci95_high', c + '_excludes_zero')], prow)
    ci = {c: np.percentile(100 * boot[c], [2.5, 97.5], axis=1) for c in CONDITIONS}
    fa.write_csv(os.path.join(a.out, '22e_rescore_final_ci.csv'),
                 ['model'] + [x for c in CONDITIONS for x in (c + '_final_pct', c + '_ci95_low', c + '_ci95_high')],
                 [[m] + [x for c in CONDITIONS for x in ('%.2f' % (100 * fin[c][i]), '%.2f' % ci[c][0][i], '%.2f' % ci[c][1][i])]
                  for i, m in enumerate(M)])

    # ---------------------------------------------------------------- per-model counts
    mrow = []
    for i, m in enumerate(M):
        L = [lint.get((m, rid)) for rid in ids]
        mrow.append([m, sum(1 for x in L if x and x[0] > 0), sum(x[0] for x in L if x), sum(1 for x in L if x and x[1] > 0),
                     sum(x[1] for x in L if x), sum(1 for x in L if x and x[2]),
                     int((dims['js_checks']['linting'][i] < 1).sum()), int((dims['js_checks']['vulnerabilities'][i] < 1).sum()),
                     int(D.dim[T]['functional_correctness'][i].sum()), int(dims['value_match']['functional_correctness'][i].sum())])
    fa.write_csv(os.path.join(a.out, '22c_rescore_by_model.csv'),
                 ['model', 'records_with_lint_messages', 'lint_messages', 'records_with_security_messages', 'security_messages',
                  'records_with_parse_error', 'records_lint_score_below_1', 'records_vuln_score_below_1',
                  'fc_passes_original', 'fc_passes_value_match'], mrow)

    # ---------------------------------------------------------------- controls
    crow = []
    if a.controls and os.path.isdir(a.controls):
        cruns = fa.load_runs(a.controls)
        for name in sorted(cruns):
            recs = {rid: r for (t, rid), r in cruns[name]['records'].items() if t == T}
            if not recs:
                continue
            cl = lint_all(env, {rid: r['extracted_candidate'] for rid, r in recs.items()
                                if isinstance(r.get('extracted_candidate'), str) and r['extracted_candidate'].strip()})
            tot = {c: [] for c in CONDITIONS}
            for rid, r in recs.items():
                s0 = {d: fa.dim_score(r, d) for d in w}
                new = rescored_dims(r, cl.get(rid))
                variants = {'original': s0,
                            'js_checks': dict(s0, **{d: v for d, v in new.items() if d != 'functional_correctness'}),
                            'value_match': dict(s0, **{d: v for d, v in new.items() if d == 'functional_correctness'}),
                            'both': dict(s0, **new)}
                for c in CONDITIONS:
                    tot[c].append(sum(w[d] * variants[c][d] for d in w) / sum(w.values()))
            crow.append([name, len(recs), sum(1 for x in cl.values() if x[2])] + ['%.2f' % (100 * np.mean(tot[c])) for c in CONDITIONS])
        fa.write_csv(os.path.join(a.out, '22f_rescore_controls.csv'),
                     ['control', 'translation_records', 'records_with_parse_error'] + [c + '_translation_pct' for c in CONDITIONS], crow)

    # ---------------------------------------------------------------- summary
    S = ['# Re-scoring of the stored translation responses', '',
         'Runs: %s. Tools: %s.' % (a.runs, ', '.join('%s %s' % kv for kv in sorted(versions.items()))),
         'Seed %d, %d resamples (the same resampled records for all four conditions).' % (a.seed, a.bootstrap), '',
         '| Model | ' + ' | '.join('%s: translation / final / rank' % c for c in CONDITIONS) + ' |',
         '|---|' + '---|' * len(CONDITIONS)]
    for i, m in enumerate(M):
        S.append('| %s | ' % m + ' | '.join('%.2f / %.2f / %d' % (100 * comps[c][T][i].mean(), 100 * fin[c][i], rank[c][i])
                                            for c in CONDITIONS) + ' |')
    S += ['']
    for c in CONDITIONS[1:]:
        moved = [M[i] for i in range(len(M)) if rank[c][i] != rank['original'][i]]
        S.append('%s: final-score change %.2f to %.2f points; Kendall tau with the original ranking %.3f; models whose rank changes: %s.'
                 % (c, 100 * (fin[c] - fin['original']).min(), 100 * (fin[c] - fin['original']).max(),
                    fa.kendall_tau(fin['original'], fin[c]), ', '.join(moved) or 'none'))
    S += ['', 'Adjacent pairs (original order) whose paired 95% interval excludes zero: ' +
          '; '.join('%s %d of %d' % (c, sum(1 for r in prow if r[2 + 4 * k + 3] == 'yes'), len(prow)) for k, c in enumerate(CONDITIONS)) + '.',
          '', 'ESLint messages by rule (all models): ' + ', '.join('%s %d' % kv for kv in rules.most_common(12)) + '.', '']
    for r in mrow:
        S.append('%s: lint messages on %d records (%d messages), security messages on %d records (%d), parse errors %d, '
                 'lint score below 1 on %d, vulnerability score below 1 on %d; correctness passes %d -> %d of %d.'
                 % (r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], len(ids)))
    if crow:
        S += ['', 'Controls (translation score, %): ' + '; '.join(
            '%s %s' % (r[0], ' / '.join(r[3:])) for r in crow) + ' (' + ' / '.join(CONDITIONS) + ').']
    open(os.path.join(a.out, '22_rescore_summary.md'), 'w').write('\n'.join(S) + '\n')
    json.dump(versions, open(os.path.join(a.out, '22_rescore_versions.json'), 'w'), indent=1)
    print('\n'.join(S))


if __name__ == '__main__':
    main()
