#!/usr/bin/env bash
# rerun_token_budget.sh -- rerun FACETS models with a larger output-token budget.
#
# The October study capped every response at 4,096 tokens. qwen3.6 and
# nemotron-3.5-lightning spent that budget on reasoning and returned empty
# answers on many records. This script reruns chosen models with a larger
# budget into a NEW output folder; the original runs are not touched.
#
# Run it from anywhere on the server, one step at a time:
#
#   bash rerun_token_budget.sh check    # start Ollama, write the config, run the preflight (no GPU work)
#   bash rerun_token_budget.sh pull     # download the models that were deleted after the study
#   bash rerun_token_budget.sh smoke    # 2 records per task per model, to confirm answers are no longer empty
#   bash rerun_token_budget.sh run      # the full rerun (long; start it inside tmux)
#   bash rerun_token_budget.sh status   # progress and truncation counts so far
#
# Settings (override on the command line, e.g. MAX_TOKENS=8192 bash rerun_token_budget.sh check):
set -euo pipefail

REPO="${REPO:-$HOME/codebase/facets}"
OLLAMA_DIR="${OLLAMA_DIR:-$HOME/codebase/ollama}"
MODELS="${MODELS:-qwen3.6 nemotron-3.5-lightning}"   # registry aliases from config/models.yaml
MAX_TOKENS="${MAX_TOKENS:-16384}"                    # was 4096 in the study
NUM_CTX="${NUM_CTX:-20480}"                          # context window; must exceed prompt + MAX_TOKENS
PROVIDER_TIMEOUT="${PROVIDER_TIMEOUT:-1800}"         # seconds per request; was 900
BASE_CONFIG="${BASE_CONFIG:-experiments/final-study.yaml}"
OUT="${OUT:-reports/runs_tok${MAX_TOKENS}}"
CFG="experiments/rerun-tok${MAX_TOKENS}.yaml"
STEP="${1:-check}"

cd "$REPO"
if ! command -v facets >/dev/null 2>&1; then
  for venv in .venv venv; do
    if [ -f "$venv/bin/activate" ]; then . "$venv/bin/activate"; break; fi
  done
fi
command -v facets >/dev/null 2>&1 || { echo "The 'facets' command is not on PATH. Activate the study's Python environment and retry."; exit 1; }

say() { printf '\n== %s ==\n' "$*"; }

start_ollama() {
  say "Ollama container"
  if [ -z "$(docker ps -q -f 'name=^ollama$')" ]; then
    (cd "$OLLAMA_DIR" && docker compose up -d)
    sleep 5
  fi
  docker exec ollama ollama --version
  docker exec ollama ollama list
}

write_config() {
  say "Config $CFG"
  python3 - "$BASE_CONFIG" "$CFG" "$MAX_TOKENS" "$NUM_CTX" "$PROVIDER_TIMEOUT" "$OUT" $MODELS <<'PY'
import sys, yaml
base, out, max_tokens, num_ctx, timeout, out_dir, *models = sys.argv[1:]
cfg = yaml.safe_load(open(base, encoding='utf-8'))
original = cfg.get('max_tokens')
cfg['max_tokens'] = int(max_tokens)
cfg['provider_extras'] = {'num_ctx': int(num_ctx)}
cfg.setdefault('timeouts', {})['provider_s'] = int(timeout)
cfg['output_dir'] = out_dir
cfg['models'] = models
header = ('# Written by rerun_token_budget.sh from %s.\n'
          '# Differences from the study config: max_tokens %s -> %s, provider_extras.num_ctx = %s,\n'
          '# timeouts.provider_s = %s, output_dir, and the model list. Everything else is unchanged.\n'
          % (base, original, max_tokens, num_ctx, timeout))
open(out, 'w', encoding='utf-8').write(header + yaml.safe_dump(cfg, sort_keys=False))
print(header + 'models: ' + ', '.join(models))
PY
}

model_tags() {
  python3 - $MODELS <<'PY'
import sys, yaml
reg = yaml.safe_load(open('config/models.yaml', encoding='utf-8'))
aliases = reg.get('aliases') or {}
for name in sys.argv[1:]:
    while name in aliases:
        name = aliases[name]
    print(reg['models'][name]['model'])
PY
}

report() {  # report <run-root>
  python3 - "$1" <<'PY'
import json, os, sys
root = sys.argv[1]
if not os.path.isdir(root):
    print('no runs under', root); sys.exit(0)
print('%-26s %8s %10s %8s %10s %12s %8s' % ('run', 'records', 'hit limit', 'empty', 'errors', 'median tok', 'final'))
for name in sorted(os.listdir(root)):
    path = os.path.join(root, name, 'results.jsonl')
    if not os.path.exists(path):
        continue
    recs = [json.loads(l) for l in open(path, encoding='utf-8') if l.strip()]
    trunc = sum(1 for r in recs if r.get('response_stop_reason') == 'length')
    empty = sum(1 for r in recs if isinstance((r.get('details') or {}).get('candidate_failure'), str))
    errors = sum(1 for r in recs if r.get('status') == 'error')
    toks = sorted((r.get('llm_response') or {}).get('completion_tokens') or 0 for r in recs)
    final = None
    spath = os.path.join(root, name, 'summary.json')
    if os.path.exists(spath):
        final = json.load(open(spath, encoding='utf-8')).get('final_score')
    print('%-26s %8d %10d %8d %10d %12s %8s' % (name, len(recs), trunc, empty, errors,
                                               toks[len(toks) // 2] if toks else '-', final))
PY
}

case "$STEP" in
  check)
    start_ollama
    write_config
    say "Evaluator image"
    docker image inspect facets-evaluator:revised-v1 >/dev/null 2>&1 \
      && echo "facets-evaluator:revised-v1 present" \
      || echo "MISSING: build it with  docker build -f docker/evaluator.Dockerfile -t facets-evaluator:revised-v1 ."
    say "Models needed"
    installed="$(docker exec ollama ollama list | awk 'NR>1 {print $1}')"
    for tag in $(model_tags) nomic-embed-text:latest; do
      if grep -qx "$tag" <<<"$installed"; then echo "present  $tag"; else echo "MISSING  $tag   (run: bash $0 pull)"; fi
    done
    say "Preflight (facets doctor)"
    facets doctor --config "$CFG" --live-provider-check || echo "Preflight reported problems (expected until the models are pulled)."
    ;;
  pull)
    start_ollama
    for tag in $(model_tags) nomic-embed-text:latest; do
      say "Pulling $tag"
      docker exec ollama ollama pull "$tag"
    done
    mkdir -p "$OUT"
    {
      echo "Recorded $(date -u +%Y-%m-%dT%H:%M:%SZ)"
      docker exec ollama ollama --version
      docker exec ollama ollama list
      for tag in $(model_tags); do echo "---- $tag"; docker exec ollama ollama show "$tag"; done
    } > "$OUT/model_provenance.txt" 2>&1
    say "Model digests and quantization saved to $OUT/model_provenance.txt"
    cat "$OUT/model_provenance.txt"
    ;;
  smoke)
    start_ollama
    [ -f "$CFG" ] || write_config
    for m in $MODELS; do
      say "Smoke run: $m (2 records per task)"
      if [ -d "${OUT}_smoke/$m" ]; then echo "already done: ${OUT}_smoke/$m"; continue; fi
      facets run "$m" --config "$CFG" --limit 2 --output-dir "${OUT}_smoke" || echo "(exit code $? from $m)"
    done
    say "Smoke result (hit limit and empty should now be 0 or close to it)"
    report "${OUT}_smoke"
    ;;
  run)
    start_ollama
    [ -f "$CFG" ] || write_config
    for m in $MODELS; do
      say "Full run: $m  ->  $OUT/$m   (started $(date))"
      if [ -f "$OUT/$m/manifest.json" ]; then
        facets resume "$OUT/$m" || echo "(exit code $? from $m; 3 means incomplete)"
      else
        facets run "$m" --config "$CFG" --output-dir "$OUT" || echo "(exit code $? from $m; 3 means incomplete)"
      fi
    done
    say "Done ($(date))"
    report "$OUT"
    ;;
  status)
    report "$OUT"
    ;;
  *)
    echo "Unknown step '$STEP'. Use: check | pull | smoke | run | status"; exit 1 ;;
esac
