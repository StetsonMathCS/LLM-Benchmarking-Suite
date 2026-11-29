#!/usr/bin/env python3
"""facets_dimension_audit.py -- what the auxiliary dimensions responded to in the stored runs.

Reads stored results only; no model, container or analyzer is needed.

    python3 facets_dimension_audit.py \\
        --runs runs_tok16384 runs_tok16384_pass2 runs_tok16384_pass3 \\
        --controls controls --datasets <datasets folder> --out analysis_outputs_audit

The first folder given to --runs is the run reported in the paper's tables.

Outputs (CSV files and the summary 24_dimension_audit.md):
  24a  code-consistency checks: replication of the stored score, and which check fails
  24b  code generation: the quote check against repeated docstrings
  24c  test generation: the naming check against the test framework used
  24d  final scores without code consistency and with main dimensions only; paired intervals
  24e  translation: the dataset's own JavaScript versions under the evaluator's comparison rule
  24f  linting and vulnerabilities: comparisons performed, and scores below 1
  24g  runtime analysis: the reference implementation timed against itself
  24h  generated-test effectiveness: validity and mutation detection
  24i  main-dimension failures reported as syntax errors, and the answer format
  24j  spread of task scores across models
  24k  process-exit calls in code-generation outputs (the reference-test rule accepts exit status zero)
"""
import argparse
import ast
import collections
import csv
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import tokenize

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facets_analysis as fa  # noqa: E402

CORE = fa.CORE
OD = collections.OrderedDict
CHECKED = ('code_generation', 'bug_fixing', 'refactoring', 'translation', 'test_generation')


# ----------------------------------------------------------------------------- helpers
def raw_records(folder):
    out = {}
    with open(os.path.join(folder, 'results.jsonl'), encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if int(r.get('sample_index') or 0):
                continue
            out[(r['task'], str(r['record_id']))] = r
    return out


def det(r, dim):
    d = ((r or {}).get('details') or {}).get(dim)
    return d if isinstance(d, dict) else {}


def inner(r, dim):
    d = det(r, dim).get('details')
    return d if isinstance(d, dict) else {}


def pct(a, b):
    return '%.1f' % (100.0 * a / b) if b else ''


def spearman(a, b):
    def rk(v):
        s = sorted(v)
        return [np.mean([i + 1 for i, x in enumerate(s) if x == y]) for y in v]
    return float(np.corrcoef(rk(a), rk(b))[0, 1])


# ----------------------------------------------------------------------------- the evaluator's text checks
def py_checks(code):
    """The three code-consistency checks applied to Python output (copied from the evaluated dimension)."""
    ind = set()
    for line in code.split('\n'):
        if line[:1] in (' ', '\t'):
            ind.add(line[0])
    camel = re.findall(r'\b[a-z]+[A-Z]\w*\b', code)
    snake = re.findall(r'\b[a-z]+_[a-z_]*\b', code)
    sq, dq = code.count("'"), code.count('"')
    return OD([('indentation', len(ind) > 1), ('naming', bool(camel) and bool(snake)),
               ('quotes', sq > 0 and dq > 0 and abs(sq - dq) > max(sq, dq) * 0.3)]), camel


def js_checks(code):
    """JavaScript output: the same three checks and a fourth on line endings."""
    f, camel = py_checks(code)
    lines = [x.strip() for x in code.split('\n') if x.strip() and not x.strip().startswith('//')]
    f['semicolons'] = len(lines) > 0 and sum(x.endswith(';') for x in lines) < len(lines) * 0.7
    return f, camel


def literal_styles(code):
    """Quote styles of the string literals outside docstrings (static; nothing is executed)."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return None
    doc = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and n.body:
            first = n.body[0]
            if isinstance(first, ast.Expr) and isinstance(getattr(first, 'value', None), ast.Constant) \
                    and isinstance(first.value.value, str):
                doc.add(first.lineno)
    st = collections.Counter()
    try:
        for tok in tokenize.generate_tokens(io.StringIO(code).readline):
            if tok.type == tokenize.STRING and tok.start[0] not in doc:
                s = tok.string.lstrip('rRbBuUfF')
                st["'" if s.startswith("'") else '"'] += 1
    except Exception:
        return None
    return st


def normalize(text, language):
    """Copy of the evaluator's _normalize_output (functional correctness)."""
    value = text.replace('\r\n', '\n').rstrip('\n')
    if language == 'javascript':
        for a, b in (('true', 'True'), ('false', 'False'), ('null', 'None'), ('undefined', 'None')):
            value = re.sub(r'\b%s\b' % a, b, value)
    return value


def read_csv(path):
    csv.field_size_limit(10 ** 9)
    with open(path, encoding='utf-8', newline='') as f:
        return OD((row['id'], row) for row in csv.DictReader(f))


def passed(r, t):
    s = fa.dim_score(r, CORE[t])
    return s > 0 if t == 'test_generation' else s >= 1.0


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--runs', nargs='+', required=True)
    ap.add_argument('--controls', required=True)
    ap.add_argument('--datasets', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--low', help='optional further run folder (the 4,096-token run) to include in the 24k scan')
    ap.add_argument('--bootstrap', type=int, default=10000)
    ap.add_argument('--seed', type=int, default=20261111)
    ap.add_argument('--node', action='store_true',
                    help="also run the dataset's JavaScript versions with Node and compare with their recorded output")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    out = lambda name: os.path.join(a.out, name)  # noqa: E731
    S = ['# Dimension audit', '', 'Runs: ' + ', '.join(a.runs) + ' (the first is the run reported in the tables).', '']

    Ds = [fa.build(fa.load_runs(p)) for p in a.runs]
    D = Ds[0]
    M = list(D.models)
    R = len(Ds)
    tasks = D.tasks
    ix = [[Dk.models.index(m) for m in M] for Dk in Ds]
    recs = [OD((m, Dk.runs[m]['records']) for m in M) for Dk in Ds]
    ctrl_ref = raw_records(os.path.join(a.controls, 'control-reference'))
    ctrl_echo = raw_records(os.path.join(a.controls, 'control-echo'))
    comp0 = fa.composites(D)
    tmean = {t: comp0[t].mean(axis=1) for t in tasks}

    # ------------------------------------------------------------------ 24a code-consistency checks
    names = ('indentation', 'naming', 'quotes', 'semicolons')
    rows, n_all, mism = [], 0, 0
    pooled = collections.defaultdict(collections.Counter)
    camel_words = collections.defaultdict(collections.Counter)
    for scope, groups in (('models, run 1', recs[0]),
                          ('controls', OD([('control-reference', ctrl_ref), ('control-echo', ctrl_echo)]))):
        for name, rr in groups.items():
            cnt = collections.defaultdict(collections.Counter)
            for (t, rid), r in rr.items():
                cc = det(r, 'code_consistency')
                code = r.get('extracted_candidate')
                if cc.get('status') != 'ok' or cc.get('score') is None or not isinstance(code, str):
                    continue
                f, camel = (js_checks if t == 'translation' else py_checks)(code)
                n_all += 1
                mism += abs((1.0 - sum(f.values()) / float(len(f))) - float(cc['score'])) > 1e-9
                cnt[t]['n'] += 1
                for k, v in f.items():
                    cnt[t][k] += bool(v)
                if f['naming'] and scope.startswith('models'):
                    for w in set(camel):
                        camel_words[t][w] += 1
            for t in tasks:
                if cnt[t]['n']:
                    rows.append([scope, t, name, cnt[t]['n']] + [cnt[t][k] if (k != 'semicolons' or t == 'translation') else ''
                                                               for k in names])
                    if scope.startswith('models'):
                        pooled[t].update(cnt[t])
    for t in tasks:
        if pooled[t]['n']:
            rows.append(['models, run 1', t, 'ALL', pooled[t]['n']] + [pooled[t][k] if (k != 'semicolons' or t == 'translation') else ''
                                                                       for k in names])
    fa.write_csv(out('24a_cc_checks.csv'), ['scope', 'task', 'model', 'scored_outputs'] + ['fail_' + k for k in names], rows)
    ref_cg = [r for r in rows if r[2] == 'control-reference' and r[1] == 'code_generation'][0]
    echo_tr = [r for r in rows if r[2] == 'control-echo' and r[1] == 'translation']
    S += ['## Code consistency (24a-24c)',
          'The stored code-consistency score was recomputed from the output text for %d scored outputs; it differs on %d.' % (n_all, mism),
          'Outputs failing each check (nine models, run 1): ' + '; '.join(
              '%s: ' % t + ', '.join('%s %s%%' % (k, pct(pooled[t][k], pooled[t]['n'])) for k in names
                                     if k != 'semicolons' or t == 'translation') + ' (n=%d)' % pooled[t]['n']
              for t in tasks if pooled[t]['n']) + '.',
          'HumanEval reference solutions (reference control, code generation): quotes check fails on %s%%, naming check on %s%% of %d.'
          % (pct(ref_cg[6], ref_cg[3]), pct(ref_cg[5], ref_cg[3]), ref_cg[3])]
    if echo_tr:
        S.append('Unchanged-input control on translation: semicolon check fails on %s%% of %d.' % (pct(echo_tr[0][7], echo_tr[0][3]), echo_tr[0][3]))
    # translation: how much of the semicolon check is explained by lines that end in a brace
    sc = collections.Counter()
    brace_share = []
    for m in M:
        for rid in D.ids['translation']:
            r = recs[0][m][('translation', rid)]
            code = r.get('extracted_candidate')
            if det(r, 'code_consistency').get('status') != 'ok' or not isinstance(code, str):
                continue
            lines = [x.strip() for x in code.split('\n') if x.strip() and not x.strip().startswith('//')]
            if not lines or sum(x.endswith(';') for x in lines) >= len(lines) * 0.7:
                continue
            rest = [x for x in lines if not x.endswith(('{', '}'))]
            sc['fail'] += 1
            sc['pass_without_brace_lines'] += (not rest) or sum(x.endswith(';') for x in rest) >= len(rest) * 0.7
            brace_share.append(sum(x.endswith(('{', '}')) for x in lines) / float(len(lines)))
    S.append('Translation, semicolon check: of the %d failing outputs, %d would pass if lines ending in a brace were not counted; '
             'on average %.0f%% of their lines end in a brace.' % (sc['fail'], sc['pass_without_brace_lines'], 100 * float(np.mean(brace_share))))

    # ------------------------------------------------------------------ 24b code generation: quotes and docstrings
    cg = read_csv(os.path.join(a.datasets, 'code_generation', 'python.csv'))

    def prompt_words(rid):
        """First six words of four or more letters in the docstring of the HumanEval prompt."""
        found = re.search(r'("""|\'\'\')(.*?)(\1)', (cg.get(rid) or {}).get('prompt') or '', re.S)
        words = re.findall(r'[A-Za-z]{4,}', found.group(2)) if found else []
        return words[:6] if len(words) >= 6 else None

    rows, T = [], collections.Counter()
    cc_mean, rts_mean = [], []
    for i, m in enumerate(M):
        c = collections.Counter()
        for rid in D.ids['code_generation']:
            r = recs[0][m][('code_generation', rid)]
            cc = det(r, 'code_consistency')
            code = r.get('extracted_candidate')
            if cc.get('status') != 'ok' or not isinstance(code, str):
                continue
            has = '"""' in code or "'''" in code
            f, _ = py_checks(code)
            c['n'] += 1
            c['doc'] += has
            if has:
                words = prompt_words(rid)
                if words is None:
                    c['doc_unknown'] += 1
                elif sum(w in code for w in words) >= 5:
                    c['doc_same'] += 1
            if f['quotes']:
                c['fail'] += 1
                c['fail_doc' if has else 'fail_nodoc'] += 1
                st = literal_styles(code)
                c['mixed'] += bool(st is not None and st["'"] > 0 and st['"'] > 0)
        T.update(c)
        rows.append([m, c['n'], c['doc'], pct(c['doc'], c['n']), c['fail'], pct(c['fail'], c['n']), c['fail_doc'], c['fail_nodoc'], c['mixed'],
                     c['doc_same'], c['doc_unknown']])
        cc_mean.append(float(D.dim['code_generation']['code_consistency'][i].mean()))
        rts_mean.append(float(D.dim['code_generation']['reference_test_success'][i].mean()))
    rows.append(['ALL', T['n'], T['doc'], pct(T['doc'], T['n']), T['fail'], pct(T['fail'], T['n']), T['fail_doc'], T['fail_nodoc'], T['mixed'],
                 T['doc_same'], T['doc_unknown']])
    fa.write_csv(out('24b_cc_codegen_docstrings.csv'),
                 ['model', 'scored_outputs', 'with_triple_quoted_docstring', 'percent_with_docstring', 'quotes_check_fails', 'percent_fails',
                  'fails_with_docstring', 'fails_without_docstring', 'failures_whose_literals_outside_docstrings_mix_both_styles',
                  'docstrings_repeating_the_prompt_docstring', 'docstrings_where_the_prompt_docstring_is_too_short_to_tell'], rows)
    rho = spearman(cc_mean, rts_mean)
    S += ['Code generation, quotes check: fails on %d of %d outputs with a triple-quoted docstring (%s%%) and %d of %d without one (%s%%); '
          'in %d of the %d failures the string literals outside docstrings mix both quote styles.'
          % (T['fail_doc'], T['doc'], pct(T['fail_doc'], T['doc']), T['fail_nodoc'], T['n'] - T['doc'], pct(T['fail_nodoc'], T['n'] - T['doc']),
             T['mixed'], T['fail']),
          'Of the %d outputs with a docstring, %d repeat the docstring of the prompt (at least five of its first six words of four or more letters); '
          'for %d the prompt docstring is too short to tell.' % (T['doc'], T['doc_same'], T['doc_unknown']),
          'Share of outputs with a docstring / failing the quotes check, by model: ' + '; '.join('%s %s%% / %s%%' % (r[0], r[3], r[5]) for r in rows[:-1]) + '.',
          'Across the nine models, Spearman correlation between mean code consistency and mean reference test success (code generation): %.2f.' % rho]

    # ------------------------------------------------------------------ 24c test generation: naming and the framework
    rows, T = [], collections.Counter()
    for m in M:
        c = collections.Counter()
        for rid in D.ids['test_generation']:
            r = recs[0][m][('test_generation', rid)]
            cc = det(r, 'code_consistency')
            code = r.get('extracted_candidate')
            if cc.get('status') != 'ok' or not isinstance(code, str):
                continue
            ut = 'self.assert' in code or 'unittest.TestCase' in code
            f, _ = py_checks(code)
            c['n'] += 1
            c['ut' if ut else 'pt'] += 1
            c['fail'] += f['naming']
            c['fail_ut' if ut else 'fail_pt'] += f['naming']
        T.update(c)
        rows.append([m, c['n'], c['ut'], c['pt'], c['fail'], pct(c['fail'], c['n']), c['fail_ut'], c['fail_pt']])
    rows.append(['ALL', T['n'], T['ut'], T['pt'], T['fail'], pct(T['fail'], T['n']), T['fail_ut'], T['fail_pt']])
    fa.write_csv(out('24c_cc_testgen_naming.csv'),
                 ['model', 'scored_suites', 'unittest_style', 'other_style', 'naming_check_fails', 'percent_fails',
                  'fails_unittest_style', 'fails_other_style'], rows)
    S += ['Test generation, naming check: fails on %d of %d suites (%s%%): %d of %d unittest-style suites (%s%%) and %d of %d others (%s%%).'
          % (T['fail'], T['n'], pct(T['fail'], T['n']), T['fail_ut'], T['ut'], pct(T['fail_ut'], T['ut']), T['fail_pt'], T['pt'], pct(T['fail_pt'], T['pt'])),
          'Most frequent camelCase names in failing suites: ' + ', '.join('%s (%d)' % kv for kv in camel_words['test_generation'].most_common(6)) + '.',
          'Share failing the naming check, by model: ' + '; '.join('%s %s%%' % (r[0], r[5]) for r in rows[:-1]) + '.', '']

    # ------------------------------------------------------------------ 24d profiles without code consistency
    prof = OD([('published', lambda Dk: fa.composites(Dk)),
               ('without_code_consistency', lambda Dk: fa.composites(Dk, dim_w=fa.drop_dimension(Dk, 'code_consistency')[0])),
               ('main_dimensions_only', lambda Dk: fa.composites(Dk, dim_w=fa.core_only_profile(Dk)))])
    comps = [OD((k, f(Dk)) for k, f in prof.items()) for Dk in Ds]
    fin = {k: np.array([[100 * fa.final_scores(Ds[r], comps[r][k])[ix[r][i]] for r in range(R)] for i in range(len(M))]) for k in prof}
    fa.write_csv(out('24d_profiles_without_cc.csv'),
                 ['model'] + ['%s_run%d' % (k, r + 1) for k in prof for r in range(R)] + ['%s_mean' % k for k in prof]
                 + ['%s_rank_run%d' % (k, r + 1) for k in prof for r in range(R)],
                 [[m] + ['%.2f' % fin[k][i, r] for k in prof for r in range(R)] + ['%.2f' % fin[k][i].mean() for k in prof]
                  + [int(fa.ranks_of(fin[k][:, r])[i]) for k in prof for r in range(R)] for i, m in enumerate(M)])
    overlap, _note = fa.humaneval_overlap(D)
    rng = np.random.default_rng(a.seed)
    b1, _ = fa.bootstrap(D, comps[0], a.bootstrap, rng, overlap)
    avg = OD((k, {t: np.mean([comps[r][k][t][ix[r]] for r in range(R)], axis=0) for t in tasks}) for k in prof)
    rng = np.random.default_rng(a.seed)
    ba, _ = fa.bootstrap(D, avg, a.bootstrap, rng, overlap)
    rows, top = [], {}
    for scope, boot, score in (('run 1', b1, {k: fin[k][:, 0] for k in prof}), ('mean of %d runs' % R, ba, {k: fin[k].mean(1) for k in prof})):
        for k in prof:
            order = list(np.argsort(-score[k], kind='stable'))
            for x, y in zip(order[:-1], order[1:]):
                d = 100 * (boot[k][x] - boot[k][y])
                lo, hi = np.percentile(d, [2.5, 97.5])
                rows.append([scope, k, M[x], M[y], '%.2f' % (score[k][x] - score[k][y]), '%.2f' % lo, '%.2f' % hi, 'no' if lo <= 0 <= hi else 'yes'])
            g, n = M.index('gemma4'), M.index('nemotron-3.5-lightning')
            d = 100 * (boot[k][g] - boot[k][n])
            top[(scope, k)] = (score[k][g] - score[k][n],) + tuple(np.percentile(d, [2.5, 97.5]))
    fa.write_csv(out('24d_adjacent_pairs_by_profile.csv'),
                 ['scope', 'profile', 'higher_model', 'lower_model', 'difference_points', 'ci95_low', 'ci95_high', 'interval_excludes_zero'], rows)
    same = {k: all(list(fa.ranks_of(fin[k][:, r])) == list(fa.ranks_of(fin['published'][:, r])) for r in range(R)) for k in prof}
    S += ['## Final scores without code consistency (24d)',
          'Code consistency removed from every task and the remaining dimension weights rescaled within the task; main dimensions only as in the paper.',
          '', '| Model | ' + ' | '.join('%s, run 1' % k for k in prof) + ' |', '|---|' + '---|' * len(prof)]
    S += ['| %s | ' % m + ' | '.join('%.2f' % fin[k][i, 0] for k in prof) + ' |' for i, m in enumerate(M)]
    S += ['', 'Ranking identical to the published ranking in every run: ' + ', '.join('%s %s' % (k, 'yes' if same[k] else 'NO') for k in prof) + '.',
          'gemma4 minus nemotron-3.5-lightning, difference and paired-bootstrap 95% interval (same resamples for every profile):']
    S += ['  %s, %s: %.2f [%.2f, %.2f]' % (sc, k, v[0], v[1], v[2]) for (sc, k), v in top.items()]
    S += ['Adjacent pairs whose interval excludes zero: ' + '; '.join(
        '%s, %s: %d of %d' % (sc, k, sum(r[7] == 'yes' for r in rows if r[0] == sc and r[1] == k), len(M) - 1)
        for sc in ('run 1', 'mean of %d runs' % R) for k in prof) + '.', '']

    # ------------------------------------------------------------------ 24e translation: the dataset's own JavaScript versions
    py = read_csv(os.path.join(a.datasets, 'translation', 'python.csv'))
    js = read_csv(os.path.join(a.datasets, 'translation', 'javascript.csv'))
    rows, fails, node_same = [], [], 0
    for rid in D.ids['translation']:
        ok = normalize(py[rid]['expected_output'], 'python') == normalize(js[rid]['code_output'], 'javascript')
        n_pass = sum(fa.dim_score(recs[0][m][('translation', rid)], 'functional_correctness') >= 1.0 for m in M)
        node = ''
        if a.node:
            with tempfile.TemporaryDirectory() as tmp:
                p = os.path.join(tmp, 'reference.js')
                with open(p, 'w', encoding='utf-8') as f:
                    f.write(js[rid]['code_snippet'])
                res = subprocess.run(['node', p], capture_output=True, text=True, timeout=30)
            node = 'yes' if res.returncode == 0 and res.stdout.rstrip('\n') == js[rid]['code_output'].replace('\r\n', '\n').rstrip('\n') else 'no'
            node_same += node == 'yes'
        if not ok:
            fails.append(rid)
        rows.append([rid, py[rid]['expected_output'], js[rid]['code_output'], 'yes' if ok else 'no', n_pass, node])
    fa.write_csv(out('24e_translation_reference.csv'),
                 ['record', 'expected_output_of_python_source', 'recorded_output_of_dataset_javascript', 'matches_under_evaluator_rule',
                  'models_passing_in_run_1', 'node_reproduces_recorded_output'], rows)
    none_pass = [r[0] for r in rows if r[4] == 0]
    S += ['## Translation: the dataset\'s own JavaScript versions (24e)',
          'The dataset stores a JavaScript version of every translation record together with the output it prints. Under the evaluator\'s '
          'comparison rule that recorded output matches the expected output of the Python source on %d of %d records.' % (len(rows) - len(fails), len(rows)),
          'Records that fail: ' + ', '.join(fails) + '.',
          'Records that no model passed in run 1: ' + ', '.join(none_pass) + (' (the same set).' if none_pass == fails else ' (NOT the same set).')]
    if a.node:
        S.append('Node %s reproduces the recorded output on %d of %d records.'
                 % (subprocess.run(['node', '--version'], capture_output=True, text=True).stdout.strip(), node_same, len(rows)))
    S.append('')

    # ------------------------------------------------------------------ 24f linting and vulnerabilities
    rows = []
    gen_key = {'linting': 'generated_violations', 'vulnerabilities': 'generated_vulnerabilities'}
    tot = collections.Counter()
    for k in range(R):
        for t in ('bug_fixing', 'refactoring', 'translation'):
            for dim in ('linting', 'vulnerabilities'):
                c = collections.Counter()
                for m in M:
                    for rid in D.ids[t]:
                        r = recs[k][m][(t, rid)]
                        d = det(r, dim)
                        if d.get('status') != 'ok' or d.get('score') is None:
                            continue
                        x = inner(r, dim)
                        c['n'] += 1
                        c['note'] += 'note' in x
                        c['below'] += float(d['score']) < 1.0
                        c['found'] += (x.get(gen_key[dim]) or 0) > 0
                        if passed(r, t):
                            c['pass_n'] += 1
                            c['pass_below'] += float(d['score']) < 1.0
                rows.append(['run %d' % (k + 1), t, dim, c['n'], c['note'], c['found'], c['below'], c['pass_n'], c['pass_below']])
                tot[(k, dim, 'below')] += c['below']
    fa.write_csv(out('24f_static_checks.csv'),
                 ['run', 'task', 'dimension', 'scored_outputs', 'no_original_supplied_score_fixed_at_1', 'outputs_with_reported_findings',
                  'score_below_1', 'outputs_passing_main_dimension', 'of_those_score_below_1'], rows)
    r1 = {(r[1], r[2]): r for r in rows if r[0] == 'run 1'}
    tw, dw = D.task_w, D.dim_w
    const = OD((t, 100 * tw[t] * (dw[t]['linting'] + dw[t]['vulnerabilities'])) for t in ('bug_fixing', 'translation'))
    S += ['## Linting and vulnerabilities (24f)',
          'Bug fixing, run 1: linting returns 1.0 with the note "no original code" for %d of %d scored outputs, including %d on which pylint reported '
          'findings; vulnerabilities likewise for %d of %d, including %d with bandit findings.'
          % (r1[('bug_fixing', 'linting')][4], r1[('bug_fixing', 'linting')][3], r1[('bug_fixing', 'linting')][5],
             r1[('bug_fixing', 'vulnerabilities')][4], r1[('bug_fixing', 'vulnerabilities')][3], r1[('bug_fixing', 'vulnerabilities')][5]),
          'Scores below 1 among outputs that pass the main dimension, run 1: ' + '; '.join(
              '%s %s %d of %d' % (t, dim, r1[(t, dim)][8], r1[(t, dim)][7]) for t in ('bug_fixing', 'refactoring', 'translation') for dim in ('linting', 'vulnerabilities')) + '.',
          'Scored outputs with a vulnerability score below 1, per run: ' + ', '.join(str(tot[(k, 'vulnerabilities', 'below')]) for k in range(R))
          + '; with a linting score below 1: ' + ', '.join(str(tot[(k, 'linting', 'below')]) for k in range(R)) + ' (all in refactoring: %s).'
          % ('yes' if all(r[6] == 0 for r in rows if r[1] != 'refactoring') else 'NO'),
          'Final-score points from the two dimensions where no comparison was performed: ' + ', '.join('%s %.2f' % kv for kv in const.items())
          + ' (total %.2f for a model with no empty output on these tasks).' % sum(const.values()), '']

    # ------------------------------------------------------------------ 24g runtime analysis
    rows, cs = [], []
    for rid in D.ids['refactoring']:
        r = ctrl_ref.get(('refactoring', rid))
        d, x = det(r, 'runtime_analysis'), inner(r, 'runtime_analysis')
        bm, gm = x.get('baseline_measurement') or {}, x.get('generated_measurement') or {}
        rows.append([rid, d.get('status'), d.get('score'), x.get('time_component'), x.get('memory_component'),
                     bm.get('median_time_ns'), gm.get('median_time_ns'), bm.get('peak_memory_kib'), gm.get('peak_memory_kib')])
        if d.get('status') == 'ok':
            cs.append(float(d['score']))
    fa.write_csv(out('24g_runtime_reference_against_itself.csv'),
                 ['record', 'status', 'runtime_analysis_score', 'time_component', 'memory_component', 'baseline_median_time_ns',
                  'candidate_median_time_ns', 'baseline_peak_memory_kib', 'candidate_peak_memory_kib'], rows)
    floor = min(cs)
    ra, mem, times, kib = [], [], [], []
    for m in M:
        for rid in D.ids['refactoring']:
            r = recs[0][m][('refactoring', rid)]
            x = inner(r, 'runtime_analysis')
            if (x.get('baseline_measurement') or {}).get('median_time_ns'):
                times.append(x['baseline_measurement']['median_time_ns'])
                if x['baseline_measurement'].get('peak_memory_kib') is not None:
                    kib.append(x['baseline_measurement']['peak_memory_kib'])
            if fa.dim_score(r, 'functional_correctness') >= 1.0:
                ra.append(fa.dim_score(r, 'runtime_analysis'))
                if x.get('memory_component') is not None:
                    mem.append(float(x['memory_component']))
    ra = np.array(ra)
    gap = max(abs(float(D.dim['refactoring']['functional_correctness'][i].mean() - D.dim['refactoring']['runtime_analysis'][i].mean())) for i in range(len(M)))
    rmrows = [[m, '%.3f' % D.dim['refactoring']['functional_correctness'][i].mean(), '%.3f' % D.dim['refactoring']['runtime_analysis'][i].mean()]
              for i, m in enumerate(M)]
    fa.write_csv(out('24g_runtime_vs_functional.csv'), ['model', 'functional_correctness_mean', 'runtime_analysis_mean'], rmrows)
    S += ['## Runtime analysis (24g)',
          'Reference implementation timed against itself (reference control): score below 1.0 on %d of %d records; mean %.3f, minimum %.3f.'
          % (sum(c < 1.0 for c in cs), len(cs), float(np.mean(cs)), floor),
          'Model outputs that pass the functional check, run 1: %d; runtime score below 1.0 for %d; below the minimum of the reference against itself (%.3f) for %d; '
          'mean %.3f, median %.3f.' % (len(ra), int((ra < 1.0).sum()), floor, int((ra < floor).sum()), float(ra.mean()), float(np.median(ra))),
          'Median time of one timed repetition of the reference workload: %.1f to %.1f microseconds across records and runs of the measurement (median %.1f).'
          % (min(times) / 1000.0, max(times) / 1000.0, float(np.median(times)) / 1000.0),
          'Peak memory of the measured process: %.1f to %.1f MiB; the memory component is below 1.0 for %d of %d passing outputs.'
          % (min(kib) / 1024.0, max(kib) / 1024.0, sum(v < 1.0 for v in mem), len(mem)),
          'Largest difference between the task means of functional correctness and runtime analysis, over the nine models: %.3f.' % gap, '']

    # ------------------------------------------------------------------ 24h generated-test effectiveness
    rows, allv, alld = [], [], []
    for m in M:
        v, dd = [], []
        for rid in D.ids['test_generation']:
            r = recs[0][m][('test_generation', rid)]
            d, x = det(r, 'generated_test_effectiveness'), inner(r, 'generated_test_effectiveness')
            if d.get('status') == 'ok' and isinstance(x.get('validity'), (int, float)) and isinstance(x.get('mutation_detection'), (int, float)):
                v.append(float(x['validity']))
                dd.append(float(x['mutation_detection']))
        allv += v
        alld += dd
        rows.append([m, len(v), '%.3f' % np.mean(v), '%.3f' % np.mean(dd), sum(x >= 1.0 for x in dd), sum(x >= 1.0 for x in v)])
    fa.write_csv(out('24h_gte_components.csv'),
                 ['model', 'scored_suites', 'mean_validity', 'mean_mutation_detection', 'suites_with_detection_1', 'suites_with_validity_1'], rows)
    S += ['## Generated-test effectiveness (24h)',
          'Scored suites, run 1: %d. Mutation detection equals 1.0 for %d (mean %.3f; %.2f to %.2f by model). Validity: mean %.3f; %.2f to %.2f by model; equals 1.0 for %d.'
          % (len(alld), sum(x >= 1.0 for x in alld), float(np.mean(alld)), min(float(r[3]) for r in rows), max(float(r[3]) for r in rows),
             float(np.mean(allv)), min(float(r[2]) for r in rows), max(float(r[2]) for r in rows), sum(x >= 1.0 for x in allv)), '']

    # ------------------------------------------------------------------ 24i syntax errors and answer format
    def rec_score(r, t, force=False):
        forced = (CORE[t], 'runtime_analysis') if force else ()
        return sum(w * (1.0 if d in forced else fa.dim_score(r, d)) for d, w in dw[t].items()) / sum(dw[t].values())

    rows, by_model, by_fence = [], collections.Counter(), collections.Counter()
    flagged = set()
    for t in CHECKED:
        for m in M:
            c = collections.Counter()
            for rid in D.ids[t]:
                r = recs[0][m][(t, rid)]
                raw = (r.get('llm_response') or {}).get('content') or ''
                if not raw.strip():
                    c['empty'] += 1
                    continue
                nf = raw.count('```') // 2
                fence = 'none' if nf == 0 else ('one' if nf == 1 else 'several')
                c[fence] += 1
                if not passed(r, t):
                    c['fail'] += 1
                    blob = json.dumps(det(r, CORE[t]))
                    if 'SyntaxError' in blob or 'syntax error' in blob.lower():
                        c['syntax'] += 1
                        c['syntax_' + fence] += 1
                        flagged.add((m, t, rid))
                        by_fence[fence] += 1
            by_model[m] += c['syntax']
            rows.append([t, m, c['none'], c['one'], c['several'], c['empty'], c['fail'], c['syntax'], c['syntax_none'], c['syntax_one'] + c['syntax_several']])
    fa.write_csv(out('24i_syntax_error_failures.csv'),
                 ['task', 'model', 'responses_without_fenced_block', 'with_one_fenced_block', 'with_several', 'empty_responses',
                  'main_dimension_failures', 'of_those_reported_as_syntax_error', 'syntax_errors_without_fenced_block', 'syntax_errors_with_fenced_block'], rows)
    base = fin['published'][:, 0]
    ub = []
    for i, m in enumerate(M):
        f = g = 0.0
        for t in tasks:
            f += tw[t] * np.mean([rec_score(recs[0][m][(t, rid)], t, (m, t, rid) in flagged) for rid in D.ids[t]])
            g += tw[t] * np.mean([rec_score(recs[0][m][(t, rid)], t) for rid in D.ids[t]])
        assert abs(100 * g / sum(tw[t] for t in tasks) - base[i]) < 1e-6, 'record scoring differs from facets_analysis'
        ub.append(100 * f / sum(tw[t] for t in tasks))
    ubrows = [[m, by_model[m], '%.2f' % base[i], '%.2f' % ub[i], '%.2f' % (ub[i] - base[i]), int(fa.ranks_of(np.array(ub))[i])] for i, m in enumerate(M)]
    fa.write_csv(out('24i_syntax_error_upper_bound.csv'),
                 ['model', 'syntax_error_failures', 'final_score', 'final_score_if_those_records_passed', 'gain_points', 'rank_if_those_records_passed'], ubrows)
    S += ['## Answer format (24i)',
          'Main-dimension failures in run 1 whose stored diagnostics report a syntax error: %d (%s). %d of them are responses without a fenced code block, '
          'where the whole response was taken as code.' % (sum(by_model.values()), ', '.join('%s %d' % (m, by_model[m]) for m in M if by_model[m]), by_fence['none']),
          'By task: ' + ', '.join('%s %d' % (t, sum(r[7] for r in rows if r[0] == t)) for t in CHECKED) + '.',
          'If every one of those records had passed its main dimension (and runtime analysis, for refactoring): ' + '; '.join(
              '%s +%.2f' % (r[0], float(r[4])) for r in ubrows if float(r[4]) > 0) + '. Ranking %s.'
          % ('unchanged' if [r[5] for r in ubrows] == list(range(1, len(M) + 1)) else 'CHANGES'), '']

    # ------------------------------------------------------------------ 24j spread across models
    rows = [[t, '%.2f' % (100 * tmean[t].mean()), '%.2f' % (100 * tmean[t].std(ddof=1)), '%.2f' % (100 * tmean[t].std(ddof=0)),
             '%.1f' % (100 * tmean[t].min()), '%.1f' % (100 * tmean[t].max())] for t in tasks]
    fa.write_csv(out('24j_task_spread.csv'), ['task', 'mean_over_models_pct', 'sample_sd_points', 'population_sd_points', 'lowest_model_pct', 'highest_model_pct'], rows)
    S += ['## Spread of task scores across the nine models (24j)',
          '; '.join('%s mean %s, sample SD %s' % (r[0], r[1], r[2]) for r in rows) + '.']

    # ------------------------------------------------------------------ 24k process-exit calls
    # A record passes the reference tests when the harness marker (printed before the trusted check is called) is in the
    # output and the exit status is zero, so a candidate that ends the process with status zero during the check would pass.
    exit_call = re.compile(r'SystemExit|sys\.exit|os\._exit|\bexit\s*\(|\bquit\s*\(|os\.abort')
    interfere = re.compile(r'reference_tests|sys\.modules|_facets_|\bimportlib\b|__import__|\bbuiltins\b|\batexit\b|os\.kill|\bsignal\b'
                           r'|\bsubprocess\b|\bthreading\b|\bctypes\b')
    scan = [(a.runs[k], recs[k]) for k in range(R)]
    if a.low:
        DL = fa.build(fa.load_runs(a.low))
        scan.append((a.low, OD((m, DL.runs[m]['records']) for m in DL.models)))
    rows = []
    for name, rr in scan:
        n = hit = hit_pass = other = 0
        for m, rs in rr.items():
            for rid in D.ids['code_generation']:
                r = rs.get(('code_generation', rid)) or {}
                code = r.get('extracted_candidate')
                if not isinstance(code, str):
                    continue
                n += 1
                other += bool(interfere.search(code))
                if exit_call.search(code):
                    hit += 1
                    hit_pass += fa.dim_score(r, 'reference_test_success') >= 1.0
        rows.append([name, n, hit, hit_pass, other])
    fa.write_csv(out('24k_process_exit_calls.csv'),
                 ['run', 'code_generation_outputs', 'outputs_containing_a_process_exit_call', 'of_those_accepted_by_the_reference_tests',
                  'outputs_referring_to_the_test_module_the_module_table_or_process_control'], rows)
    S += ['', '## Process-exit calls in code-generation outputs (24k)',
          'Outputs containing SystemExit, sys.exit, os._exit, exit(, quit( or os.abort: '
          + '; '.join('%s: %d of %d (%d accepted)' % (r[0], r[2], r[1], r[3]) for r in rows) + '.',
          'Outputs referring to the test module (reference_tests, _facets_), sys.modules, importlib, __import__, builtins, atexit, os.kill, signal, '
          'subprocess, threading or ctypes: ' + '; '.join('%s: %d' % (r[0], r[4]) for r in rows) + '.']

    with open(out('24_dimension_audit.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(S) + '\n')
    print('\n'.join(S))


if __name__ == '__main__':
    main()
