#!/usr/bin/env sh
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# Stay in the project root
cd "$PROJECT_ROOT"

export PYTHONPATH="$PROJECT_ROOT:${PYTHONPATH:-}"

PY=python3
ENTRY="$SCRIPT_DIR/agent.py"
# PY=python3
# ENTRY=agent.py

# 1) Default values and constants
# -------------------------------------------------------------

# Common defaults (if not overridden by command line)
API="Gemini"
FOLDER_PREFIX="TEST-single"
DURATION=6

# Hyperparameters
MAX_CODE_TOKEN_LENGTH=10000
MAX_FIX_BUG_TRIES=10
MAX_REGENERATE_TRIES=10
MAX_FEEDBACK_GEN_CODE_TRIES=3
MAX_MLLM_FIX_BUGS_TRIES=3
FEEDBACK_ROUNDS=2

# 2) KNOWLEDGE_POINT
# -------------------------------------------------------------

DEFAULT_KNOWLEDGE_POINT="Linear transformations and matrices"
USE_DEFAULT_KNOWLEDGE=true
for arg in "$@"; do
    if [ "$arg" = "--knowledge_point" ] || [ "$arg" = "--knowledge_file" ]; then
        USE_DEFAULT_KNOWLEDGE=false
        break
    fi
done

# 3) execute
# -------------------------------------------------------------

if [ "$USE_DEFAULT_KNOWLEDGE" = true ]; then
    echo "INFO: Using default knowledge point: $DEFAULT_KNOWLEDGE_POINT"

    exec "$PY" "$ENTRY" \
      --API "$API" \
      --folder_prefix "$FOLDER_PREFIX" \
      --duration "$DURATION" \
      --use_feedback \
      --use_assets \
      --max_code_token_length "$MAX_CODE_TOKEN_LENGTH" \
      --max_fix_bug_tries "$MAX_FIX_BUG_TRIES" \
      --max_regenerate_tries "$MAX_REGENERATE_TRIES" \
      --max_feedback_gen_code_tries "$MAX_FEEDBACK_GEN_CODE_TRIES" \
      --max_mllm_fix_bugs_tries "$MAX_MLLM_FIX_BUGS_TRIES" \
      --feedback_rounds "$FEEDBACK_ROUNDS" \
      --knowledge_point "$DEFAULT_KNOWLEDGE_POINT" \
      "$@"
else
    exec "$PY" "$ENTRY" \
      --API "$API" \
      --folder_prefix "$FOLDER_PREFIX" \
      --duration "$DURATION" \
      --use_feedback \
      --use_assets \
      --max_code_token_length "$MAX_CODE_TOKEN_LENGTH" \
      --max_fix_bug_tries "$MAX_FIX_BUG_TRIES" \
      --max_regenerate_tries "$MAX_REGENERATE_TRIES" \
      --max_feedback_gen_code_tries "$MAX_FEEDBACK_GEN_CODE_TRIES" \
      --max_mllm_fix_bugs_tries "$MAX_MLLM_FIX_BUGS_TRIES" \
      --feedback_rounds "$FEEDBACK_ROUNDS" \
      "$@"
fi