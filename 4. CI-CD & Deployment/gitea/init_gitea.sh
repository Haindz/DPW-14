#!/usr/bin/env bash
# ==============================================================================
# CampusFlow — Layer 4: CI/CD & Deployment
# Phase 4.1: Gitea Auto-Provisioning Script (Admin, Org, Repo, Actions)
# ==============================================================================
set -euo pipefail

# ------------------------------------------------------------------------------
# Configuration (Inherit from environment or .env, fail-fast on missing secret)
# ------------------------------------------------------------------------------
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

GITEA_URL="${GITEA_URL:-http://localhost:3000}"
GITEA_CONTAINER="${GITEA_CONTAINER:-gitea}"
GITEA_ADMIN_USER="${GITEA_ADMIN_USER:-campusflow_admin}"
GITEA_ADMIN_PASSWORD="${GITEA_ADMIN_PASSWORD:-${CAMPUSFLOW_ADMIN_PASSWORD:-}}"
GITEA_ADMIN_EMAIL="${GITEA_ADMIN_EMAIL:-admin@campusflow.local}"
GITEA_ORG="${GITEA_ORG:-campusflow}"
GITEA_REPO="${GITEA_REPO:-campusflow-pipeline}"
GITEA_BRANCH="${GITEA_BRANCH:-main}"

if [ -z "${GITEA_ADMIN_PASSWORD}" ]; then
    echo "FATAL ERROR: Environment variable GITEA_ADMIN_PASSWORD is required but not set." >&2
    exit 1
fi

echo "=========================================================="
echo "CampusFlow Gitea Auto-Provisioning Starting..."
echo "Target URL        : ${GITEA_URL}"
echo "Container Name    : ${GITEA_CONTAINER}"
echo "Admin Username    : ${GITEA_ADMIN_USER}"
echo "Organization      : ${GITEA_ORG}"
echo "Repository        : ${GITEA_REPO}"
echo "Default Branch    : ${GITEA_BRANCH}"
echo "=========================================================="

# ------------------------------------------------------------------------------
# Helper: Safe Curl wrapper (hide credentials from logs)
# ------------------------------------------------------------------------------
api_call() {
    local method="$1"
    local endpoint="$2"
    local data="${3:-}"
    
    if [ -n "$data" ]; then
        curl -s -w "\n%{http_code}" -X "$method" \
            -u "${GITEA_ADMIN_USER}:${GITEA_ADMIN_PASSWORD}" \
            -H "Content-Type: application/json" \
            -H "Accept: application/json" \
            -d "$data" \
            "${GITEA_URL}${endpoint}"
    else
        curl -s -w "\n%{http_code}" -X "$method" \
            -u "${GITEA_ADMIN_USER}:${GITEA_ADMIN_PASSWORD}" \
            -H "Accept: application/json" \
            "${GITEA_URL}${endpoint}"
    fi
}

# ------------------------------------------------------------------------------
# Step 1: Wait for Gitea to become fully operational
# ------------------------------------------------------------------------------
echo "[1/7] Waiting for Gitea server readiness..."
MAX_ATTEMPTS=30
RETRY_INTERVAL=3
IS_READY=false

for attempt in $(seq 1 $MAX_ATTEMPTS); do
    HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" "${GITEA_URL}/api/v1/version" 2>/dev/null || true)
    if [ "$HTTP_CODE" = "200" ]; then
        VERSION_INFO=$(curl -s "${GITEA_URL}/api/v1/version" 2>/dev/null || echo "unknown")
        echo " -> Gitea is ready! HTTP 200. Version: ${VERSION_INFO}"
        IS_READY=true
        break
    fi
    echo " -> Attempt ${attempt}/${MAX_ATTEMPTS}: Gitea not ready yet (HTTP ${HTTP_CODE:-conn_refused}). Sleeping ${RETRY_INTERVAL}s..."
    sleep $RETRY_INTERVAL
done

if [ "$IS_READY" != "true" ]; then
    echo "ERROR: Gitea failed to become ready after $((MAX_ATTEMPTS * RETRY_INTERVAL)) seconds."
    exit 1
fi

# ------------------------------------------------------------------------------
# Step 2: Ensure Admin User Exists
# ------------------------------------------------------------------------------
echo "[2/7] Verifying admin user '${GITEA_ADMIN_USER}'..."
USER_AUTH_CODE=$(curl -s -o /dev/null -w "%{http_code}" -u "${GITEA_ADMIN_USER}:${GITEA_ADMIN_PASSWORD}" "${GITEA_URL}/api/v1/user" 2>/dev/null || true)

if [ "$USER_AUTH_CODE" = "200" ]; then
    echo " -> Admin user '${GITEA_ADMIN_USER}' already exists and authenticated successfully."
else
    echo " -> Admin user not authenticated (HTTP ${USER_AUTH_CODE}). Provisioning via Gitea CLI..."
    
    # Check if we can execute gitea command directly or via docker
    if command -v docker >/dev/null 2>&1; then
        # Try creating admin user
        docker exec -u git "${GITEA_CONTAINER}" gitea admin user create \
            --username "${GITEA_ADMIN_USER}" \
            --password "${GITEA_ADMIN_PASSWORD}" \
            --email "${GITEA_ADMIN_EMAIL}" \
            --admin \
            --must-change-password=false 2>/dev/null || {
                # If user already exists in DB but password differs, update password
                echo " -> User might exist in DB; updating password..."
                docker exec -u git "${GITEA_CONTAINER}" gitea admin user change-password \
                    --username "${GITEA_ADMIN_USER}" \
                    --password "${GITEA_ADMIN_PASSWORD}" \
                    --must-change-password=false 2>/dev/null || true
            }
    elif command -v gitea >/dev/null 2>&1; then
        gitea admin user create \
            --username "${GITEA_ADMIN_USER}" \
            --password "${GITEA_ADMIN_PASSWORD}" \
            --email "${GITEA_ADMIN_EMAIL}" \
            --admin \
            --must-change-password=false 2>/dev/null || true
    else
        echo "ERROR: Neither docker nor gitea CLI is available to provision the admin user."
        exit 1
    fi

    # Re-verify admin authentication
    USER_AUTH_CODE=$(curl -s -o /dev/null -w "%{http_code}" -u "${GITEA_ADMIN_USER}:${GITEA_ADMIN_PASSWORD}" "${GITEA_URL}/api/v1/user" 2>/dev/null || true)
    if [ "$USER_AUTH_CODE" != "200" ]; then
        echo "ERROR: Failed to authenticate as admin user '${GITEA_ADMIN_USER}' after creation (HTTP ${USER_AUTH_CODE})."
        exit 1
    fi
    echo " -> Admin user '${GITEA_ADMIN_USER}' successfully created and verified."
fi

# ------------------------------------------------------------------------------
# Step 3: Ensure Organization Exists
# ------------------------------------------------------------------------------
echo "[3/7] Verifying organization '${GITEA_ORG}'..."
ORG_RESP=$(api_call "GET" "/api/v1/orgs/${GITEA_ORG}")
ORG_CODE=$(echo "$ORG_RESP" | tail -n1)

if [ "$ORG_CODE" = "200" ]; then
    echo " -> Organization '${GITEA_ORG}' already exists."
elif [ "$ORG_CODE" = "404" ]; then
    echo " -> Creating organization '${GITEA_ORG}'..."
    CREATE_ORG_PAYLOAD=$(printf '{"username":"%s","full_name":"CampusFlow Platform","visibility":"public"}' "${GITEA_ORG}")
    CREATE_RESP=$(api_call "POST" "/api/v1/orgs" "$CREATE_ORG_PAYLOAD")
    CREATE_CODE=$(echo "$CREATE_RESP" | tail -n1)
    if [ "$CREATE_CODE" = "201" ] || [ "$CREATE_CODE" = "200" ]; then
        echo " -> Organization '${GITEA_ORG}' created successfully (HTTP ${CREATE_CODE})."
    else
        echo "ERROR: Failed to create organization '${GITEA_ORG}' (HTTP ${CREATE_CODE})."
        echo "$CREATE_RESP" | head -n -1
        exit 1
    fi
else
    echo "ERROR: Unexpected response checking organization '${GITEA_ORG}' (HTTP ${ORG_CODE})."
    exit 1
fi

# ------------------------------------------------------------------------------
# Step 4: Ensure Repository Exists
# ------------------------------------------------------------------------------
echo "[4/7] Verifying repository '${GITEA_ORG}/${GITEA_REPO}'..."
REPO_RESP=$(api_call "GET" "/api/v1/repos/${GITEA_ORG}/${GITEA_REPO}")
REPO_CODE=$(echo "$REPO_RESP" | tail -n1)

if [ "$REPO_CODE" = "200" ]; then
    echo " -> Repository '${GITEA_ORG}/${GITEA_REPO}' already exists."
elif [ "$REPO_CODE" = "404" ]; then
    echo " -> Creating repository '${GITEA_ORG}/${GITEA_REPO}' with default branch '${GITEA_BRANCH}'..."
    CREATE_REPO_PAYLOAD=$(printf '{"name":"%s","description":"CampusFlow CI/CD Pipeline and DAG Source of Truth","private":false,"auto_init":true,"default_branch":"%s","readme":"Default"}' "${GITEA_REPO}" "${GITEA_BRANCH}")
    CREATE_RESP=$(api_call "POST" "/api/v1/orgs/${GITEA_ORG}/repos" "$CREATE_REPO_PAYLOAD")
    CREATE_CODE=$(echo "$CREATE_RESP" | tail -n1)
    if [ "$CREATE_CODE" = "201" ] || [ "$CREATE_CODE" = "200" ]; then
        echo " -> Repository '${GITEA_ORG}/${GITEA_REPO}' created successfully (HTTP ${CREATE_CODE})."
    else
        echo "ERROR: Failed to create repository '${GITEA_ORG}/${GITEA_REPO}' (HTTP ${CREATE_CODE})."
        echo "$CREATE_RESP" | head -n -1
        exit 1
    fi
else
    echo "ERROR: Unexpected response checking repository '${GITEA_ORG}/${GITEA_REPO}' (HTTP ${REPO_CODE})."
    exit 1
fi

# ------------------------------------------------------------------------------
# Step 5 & 6: Enable Gitea Actions & Configure Repository Units
# ------------------------------------------------------------------------------
echo "[5/7] Configuring repository units and enabling Gitea Actions..."
PATCH_PAYLOAD='{"has_actions":true,"has_issues":true,"has_pull_requests":true}'
PATCH_RESP=$(api_call "PATCH" "/api/v1/repos/${GITEA_ORG}/${GITEA_REPO}" "$PATCH_PAYLOAD")
PATCH_CODE=$(echo "$PATCH_RESP" | tail -n1)

if [ "$PATCH_CODE" = "200" ]; then
    echo " -> Gitea Actions and repository units verified/updated successfully."
else
    echo "WARNING: PATCH repository units returned HTTP ${PATCH_CODE}. Checking current configuration..."
fi

# ------------------------------------------------------------------------------
# Step 7: Final Verification of Repository & Git Access
# ------------------------------------------------------------------------------
echo "[6/7] Verifying repository details via API..."
FINAL_RESP=$(api_call "GET" "/api/v1/repos/${GITEA_ORG}/${GITEA_REPO}")
FINAL_BODY=$(echo "$FINAL_RESP" | head -n -1)
FINAL_CODE=$(echo "$FINAL_RESP" | tail -n1)

if [ "$FINAL_CODE" != "200" ]; then
    echo "ERROR: Failed to fetch repository metadata (HTTP ${FINAL_CODE})."
    exit 1
fi

# Parse repo properties safely without requiring jq
REPO_FULL_NAME=$(echo "$FINAL_BODY" | grep -o '"full_name":"[^"]*"' | head -n1 | cut -d':' -f2 | tr -d '"')
ACTUAL_DEFAULT_BRANCH=$(echo "$FINAL_BODY" | grep -o '"default_branch":"[^"]*"' | head -n1 | cut -d':' -f2 | tr -d '"')
CLONE_URL_HTTP=$(echo "$FINAL_BODY" | grep -o '"clone_url":"[^"]*"' | head -n1 | cut -d':' -f2- | tr -d '"')
HAS_ACTIONS=$(echo "$FINAL_BODY" | grep -o '"has_actions":[^,}]*' | head -n1 | cut -d':' -f2)

echo " -> Repository Full Name  : ${REPO_FULL_NAME}"
echo " -> Default Branch        : ${ACTUAL_DEFAULT_BRANCH}"
echo " -> Clone URL (HTTP)      : ${CLONE_URL_HTTP}"
echo " -> Actions Enabled       : ${HAS_ACTIONS}"

if [ "${ACTUAL_DEFAULT_BRANCH}" != "${GITEA_BRANCH}" ]; then
    echo "WARNING: Default branch is '${ACTUAL_DEFAULT_BRANCH}', expected '${GITEA_BRANCH}'. Setting default branch..."
    BRANCH_PAYLOAD=$(printf '{"default_branch":"%s"}' "${GITEA_BRANCH}")
    api_call "PATCH" "/api/v1/repos/${GITEA_ORG}/${GITEA_REPO}" "$BRANCH_PAYLOAD" >/dev/null || true
fi

echo "[7/7] Verifying Git HTTP accessibility..."
GIT_HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" "${GITEA_URL}/${GITEA_ORG}/${GITEA_REPO}.git/info/refs?service=git-upload-pack" 2>/dev/null || true)

if [ "$GIT_HTTP_CODE" = "200" ]; then
    echo " -> Git HTTP smart endpoint is accessible (HTTP 200)."
else
    echo "WARNING: Git HTTP endpoint returned HTTP ${GIT_HTTP_CODE}."
fi

echo "=========================================================="
echo "Gitea Auto-Provisioning COMPLETED SUCCESSFULLY!"
echo "Repository : ${GITEA_URL}/${GITEA_ORG}/${GITEA_REPO}.git"
echo "=========================================================="
exit 0
