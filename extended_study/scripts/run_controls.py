#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_controls.py -- score control submissions through the real FACETS evaluator.

No model is called. For each control, every planned record gets a pre-written
"response", and the normal FACETS pipeline then evaluates it exactly as it would
evaluate a model's answer (same sandbox, same dimensions, same scoring profile).
This is the same mechanism `facets reevaluate` uses.

Controls
  echo            returns the task input unchanged (the buggy code, the code to
                  refactor, the Python to translate, the function signature, ...)
  reference       returns the dataset's own reference answer (ceiling check)
  fixed_output    returns a program that only prints the stored expected output
  generic_review  returns one fixed, content-free code review

Run from the FACETS repository root, with the same Python environment used for
the study:

    python run_controls.py --config experiments/final-study.yaml \
        --output-root reports/controls

    # quick trial first (2 records per task):
    python run_controls.py --config experiments/final-study.yaml \
        --output-root reports/controls_smoke --limit 2

Code review needs the embedding model (nomic-embed-text) on the Ollama server
named in the config. If it is not reachable, code review is skipped and the
script says so.
"""
import argparse
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

ALL = ['bug_fixing', 'code_generation', 'code_review', 'refactoring', 'test_generation', 'translation']
CONTROLS = {
    'echo': ALL,
    'reference': ['bug_fixing', 'code_generation', 'code_review', 'refactoring', 'test_generation'],
    'fixed_output': ['bug_fixing', 'translation'],
    'generic_review': ['code_review'],
}
ECHO_FIELD = {
    'bug_fixing': 'buggy_code', 'refactoring': 'original_code', 'translation': 'code_snippet',
    'code_generation': 'prompt', 'test_generation': 'code_snippet', 'code_review': 'code_snippet',
}
REFERENCE_FIELD = {
    'bug_fixing': 'fixed_code', 'refactoring': 'output_expected', 'code_generation': 'completed',
    'test_generation': 'test', 'code_review': 'review',
}
GENERIC_REVIEW = (
    'This code has several issues that should be addressed. There may be security concerns, so inputs '
    'should be validated. Error handling is incomplete and failures should be handled explicitly. '
    'Performance could be improved, and the design would benefit from clearer structure, better naming '
    'and tests. Consider refactoring for readability and maintainability.'
)


def content_for(control, task, data):
    """The text a control 'model' returns for one dataset record."""
    if control == 'echo':
        return data.get(ECHO_FIELD[task]) or data.get('instruction') or ''
    if control == 'reference':
        return data.get(REFERENCE_FIELD[task]) or ''
    if control == 'fixed_output':
        expected = data.get('expected_output') or ''
        if task == 'bug_fixing':
            return 'print(%r)' % expected
        if task == 'translation':
            return 'console.log(%s);' % json.dumps(expected)
    if control == 'generic_review':
        return GENERIC_REVIEW
    raise ValueError('no content rule for control %r on task %r' % (control, task))


def embedding_ready(config):
    emb = config.get('embedding') or {}
    base, model = emb.get('base_url'), emb.get('model', 'nomic-embed-text:latest')
    if not base:
        return False, 'config has no embedding.base_url'
    try:
        with urllib.request.urlopen(base.rstrip('/') + '/api/tags', timeout=4) as r:
            tags = json.loads(r.read().decode('utf-8'))
    except Exception as exc:  # noqa: BLE001
        return False, 'Ollama not reachable at %s (%s)' % (base, exc)
    names = [m.get('name') or m.get('model') or '' for m in tags.get('models', [])]
    if not any(n.split(':')[0] == model.split(':')[0] for n in names):
        return False, '%s is not pulled on %s' % (model, base)
    return True, 'embedding model available'


def image_present(config):
    image = (config.get('execution') or {}).get('image', 'facets-evaluator:revised-v1')
    try:
        ok = subprocess.run(['docker', 'image', 'inspect', image], capture_output=True, check=False).returncode == 0
    except FileNotFoundError:
        return False, image
    return ok, image


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--config', default='experiments/final-study.yaml')
    ap.add_argument('--output-root', default='reports/controls')
    ap.add_argument('--controls', nargs='+', choices=sorted(CONTROLS), default=sorted(CONTROLS))
    ap.add_argument('--limit', type=int, help='records per task (for a quick trial)')
    ap.add_argument('--skip-review', action='store_true', help='leave code review out even if embeddings are available')
    args = ap.parse_args()

    sys.path.insert(0, str(Path.cwd()))
    try:
        from core.base import BaseProvider, LLMResponse, ModelConfig
        from facets import SCHEMA_VERSION
        from facets.config import load_yaml
        from facets.runner import _manifest, _plan, execute_run, utc_now
        from facets.runstore import RunStore
    except Exception as exc:  # noqa: BLE001
        sys.exit('Could not import FACETS (%s: %s).\nRun this from the repository root with the study\'s Python '
                 'environment active.' % (type(exc).__name__, exc))

    class NoGeneration(BaseProvider):
        def connect(self):
            return True

        def is_available(self):
            return False

        def complete(self, prompt, system_prompt=None):
            raise RuntimeError('control run attempted a generation call; every response should be pre-written')

    base = load_yaml(args.config)
    ok, image = image_present(base)
    if not ok and (base.get('execution') or {}).get('backend', 'container') == 'container':
        sys.exit('Evaluator image %s not found. Build it first:\n'
                 '  docker build -f docker/evaluator.Dockerfile -t %s .' % (image, image))
    review_ok, review_note = (False, 'skipped by --skip-review') if args.skip_review else embedding_ready(base)
    print('code review scoring: %s' % (review_note if not review_ok else 'enabled (%s)' % review_note))

    out_root = Path(args.output_root)
    summary_rows = []
    worst = 0
    for control in args.controls:
        tasks = [t for t in CONTROLS[control] if t in (base.get('tasks') or ALL) and (review_ok or t != 'code_review')]
        if not tasks:
            print('[%s] nothing to run (its only task needs the embedding model)' % control)
            continue
        config = dict(base)
        config['tasks'] = tasks
        config.pop('models', None)
        if args.limit:
            config['limit'] = args.limit
        model_spec = {'alias': 'control-' + control, 'provider': 'control', 'model': control,
                      'credential_env': None, 'availability': 'saved_response', 'parameter_size': None,
                      'note': 'Control submission written by run_controls.py; no model was called.'}
        run_dir = out_root / ('control-' + control)
        if run_dir.exists() and any(run_dir.iterdir()):
            print('[%s] %s already exists and is not empty; remove it or choose another --output-root' % (control, run_dir))
            worst = max(worst, 2)
            continue
        plan = _plan(config, model_spec)
        store = RunStore(run_dir)
        manifest = _manifest(config, model_spec, plan)
        manifest['control'] = control
        store.initialize(manifest)
        for item in plan:
            task = item['identity_data']['task']
            text = content_for(control, task, item['record'].data)
            response = LLMResponse(content=text, model=control, provider='control', status='saved_response',
                                   stop_reason='stop').to_dict()
            store.save_response(item['identity'], {
                'schema_version': SCHEMA_VERSION, 'record_identity': item['identity'], 'prompt': None,
                'response': response, 'saved_at': utc_now(), 'origin': 'control',
            })
        print('[%s] evaluating %d records across %s ...' % (control, len(plan), ', '.join(tasks)), flush=True)
        _, code = execute_run(config, model_spec, run_dir, resume=True,
                              provider_override=NoGeneration(ModelConfig('control', control)))
        worst = max(worst, code)
        summary = json.loads((run_dir / 'summary.json').read_text(encoding='utf-8'))
        task_scores = summary.get('task_scores') or {}
        for t in tasks:
            ts = task_scores.get(t) or {}
            summary_rows.append((control, t, ts.get('record_count'), ts.get('mean_score'), ts.get('pass_rate'),
                                 ts.get('error_count')))
        dims = summary.get('dimension_scores') or {}
        print('[%s] exit code %d; dimension means: %s' % (
            control, code, ', '.join('%s=%.3f' % (k, v['mean_score']) for k, v in sorted(dims.items())
                                     if v.get('mean_score') is not None)))

    print('\n%-16s %-18s %8s %12s %10s %8s' % ('control', 'task', 'records', 'mean score', 'pass rate', 'errors'))
    for control, task, n, mean, rate, err in summary_rows:
        print('%-16s %-18s %8s %12s %10s %8s' % (control, task, n, '-' if mean is None else '%.4f' % mean,
                                                '-' if rate is None else '%.4f' % rate, err))
    out_root.mkdir(parents=True, exist_ok=True)
    (out_root / 'controls_summary.json').write_text(json.dumps(
        [dict(control=c, task=t, records=n, mean_score=m, pass_rate=r, errors=e) for c, t, n, m, r, e in summary_rows],
        indent=2), encoding='utf-8')
    print('\nRun directories and controls_summary.json are under %s' % out_root.resolve())
    if worst:
        print('Note: at least one control run did not finish cleanly (exit code %d). Exit code 3 means the run is '
              'incomplete, usually an evaluator infrastructure error; see that run\'s results.jsonl.' % worst)
    return worst


if __name__ == '__main__':
    raise SystemExit(main())
