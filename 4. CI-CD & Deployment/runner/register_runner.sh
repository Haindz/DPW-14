#!/usr/bin/env bash
# ==============================================================================
# CampusFlow — Layer 4: CI/CD & Deployment
# Phase 4.2: Gitea act_runner Safe & Idempotent Registration Script
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
for env_file in "${SCRIPT_DIR}/../.env" "${SCRIPT_DIR}/../../.env" ".env"; do
    if [ -f "$env_file" ]; then
        set -a
        # shellcheck disable=SC1090
        source "$env_file" 2>/dev/null || true
        set +a
        break
    fi
done

# ------------------------------------------------------------------------------
# Configuration
# ------------------------------------------------------------------------------
GITEA_URL="${GITEA_URL:-http://localhost:3000}"
GITEA_CONTAINER="${GITEA_CONTAINER:-gitea}"
GITEA_INSTANCE_INTERNAL="${GITEA_INSTANCE_INTERNAL:-http://gitea:3000}"
RUNNER_NAME="${RUNNER_NAME:-campusflow-local-runner}"
RUNNER_VOLUME="${RUNNER_VOLUME:-campusflow_act_runner_data}"
RUNNER_LABELS="${RUNNER_LABELS:-ubuntu-latest:docker://catthehacker/ubuntu:act-latest,python-3.11:docker://python:3.11-slim}"
GITEA_ORG="${GITEA_ORG:-campusflow}"
GITEA_REPO="${GITEA_REPO:-campusflow-pipeline}"
RUNNER_IMAGE="${RUNNER_IMAGE:-gitea/act_runner:0.2.11}"

echo "=========================================================="
echo "CampusFlow act_runner Registration Starting..."
echo "Target Runner Name : ${RUNNER_NAME}"
echo "Gitea Internal URL : ${GITEA_INSTANCE_INTERNAL}"
echo "Scoped Repository  : ${GITEA_ORG}/${GITEA_REPO}"
echo "Runner Volume      : ${RUNNER_VOLUME}"
echo "Runner Image       : ${RUNNER_IMAGE}"
echo "=========================================================="

# ------------------------------------------------------------------------------
# Step 1: Preflight Verification
# ------------------------------------------------------------------------------
echo "[1/4] Verifying Gitea server readiness..."
HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" "${GITEA_URL}/api/v1/version" 2>/dev/null || true)
if [ "$HTTP_CODE" != "200" ]; then
    echo "ERROR: Gitea server at ${GITEA_URL} is not responding with HTTP 200 (Got: ${HTTP_CODE})." >&2
    exit 1
fi
echo " -> Gitea server is online and healthy (HTTP 200)."

# ------------------------------------------------------------------------------
# Step 2: Idempotency Check
# ------------------------------------------------------------------------------
echo "[2/4] Checking existing runner registration in Gitea database..."
EXISTING_RUNNER=$(docker exec postgres psql -U gitea_user -d gitea_db -t -A -c \
    "SELECT count(*) FROM action_runner WHERE name = '${RUNNER_NAME}' AND (deleted = 0 OR deleted IS NULL);" 2>/dev/null || echo "0")

if [ "${EXISTING_RUNNER}" -gt 0 ]; then
    echo " -> Runner '${RUNNER_NAME}' is ALREADY registered in Gitea database."
    echo " -> Idempotent check satisfied. Skipping re-registration."
    echo "=========================================================="
    echo "Runner Registration Status: VERIFIED (Existing)"
    echo "=========================================================="
    exit 0
fi

# ------------------------------------------------------------------------------
# Step 3: Obtain Scoped Registration Token (Zero Plaintext Leakage)
# ------------------------------------------------------------------------------
echo "[3/4] Generating repository-scoped runner token..."
REG_TOKEN=$(docker exec -u git "${GITEA_CONTAINER}" gitea actions generate-runner-token \
    --scope "${GITEA_ORG}/${GITEA_REPO}" 2>/dev/null | tr -d '\r\n')

TOKEN_LEN=${#REG_TOKEN}
if [ "$TOKEN_LEN" -ne 40 ]; then
    echo "ERROR: Failed to obtain valid registration token from Gitea (Expected 40 chars, got ${TOKEN_LEN})." >&2
    exit 1
fi
echo " -> Repository-scoped token generated successfully (Token length: ${TOKEN_LEN} chars)."

# ------------------------------------------------------------------------------
# Step 4: Execute act_runner Registration into Persistent Volume
# ------------------------------------------------------------------------------
echo "[4/4] Registering runner '${RUNNER_NAME}' via ephemeral registration container..."
CONFIG_PATH="${SCRIPT_DIR}/config.yaml"

if [ ! -f "$CONFIG_PATH" ]; then
    echo "ERROR: Runner configuration file not found at ${CONFIG_PATH}." >&2
    exit 1
fi

CONFIG_MOUNT_PATH="${CONFIG_PATH}"
if command -v cygpath >/dev/null 2>&1; then
    CONFIG_MOUNT_PATH=$(cygpath -m "${CONFIG_PATH}")
fi

export MSYS_NO_PATHCONV=1

REG_OUTPUT=$(docker run --rm \
    --entrypoint act_runner \
    -w /data \
    -v "${RUNNER_VOLUME}:/data" \
    -v "${CONFIG_MOUNT_PATH}:/config/config.yaml:ro" \
    --network gitops-network \
    "${RUNNER_IMAGE}" register \
    --instance "${GITEA_INSTANCE_INTERNAL}" \
    --token "${REG_TOKEN}" \
    --name "${RUNNER_NAME}" \
    --labels "${RUNNER_LABELS}" \
    --config /config/config.yaml \
    --no-interactive 2>&1) || {
        echo "ERROR: act_runner registration failed:" >&2
        echo "${REG_OUTPUT}" >&2
        unset REG_TOKEN
        exit 1
    }

# Immediately unset token from shell memory
unset REG_TOKEN

# Verify registration record in database
VERIFY_COUNT=$(docker exec postgres psql -U gitea_user -d gitea_db -t -A -c \
    "SELECT count(*) FROM action_runner WHERE name = '${RUNNER_NAME}' AND (deleted = 0 OR deleted IS NULL);" 2>/dev/null || echo "0")

if [ "${VERIFY_COUNT}" -eq 1 ]; then
    echo " -> Registration record confirmed in Gitea database."
    echo "=========================================================="
    echo "act_runner '${RUNNER_NAME}' Registered SUCCESSFULLY!"
    echo "=========================================================="
    exit 0
else
    echo "ERROR: Registration record was not found in Gitea database." >&2
    exit 1
fi
