#!/usr/bin/env bash
# One-command path: pre-flight -> cdk deploy -> register customers -> smoke test. Stops at the first failure.
#
#   MODEL_ID=<bedrock model or inference profile id> scripts/deploy.sh
#   optional: MEMORY_ID=<agentcore memory id>  REGION=us-east-1  CUSTOMERS="acme-retail globex-fintech"
#
# Needs AWS credentials, a bootstrapped account (npx aws-cdk@2 bootstrap) and a running Docker daemon (CDK builds the images).
set -euo pipefail
cd "$(dirname "$0")/.."
: "${MODEL_ID:?set MODEL_ID to the Bedrock model or inference profile id you have access to}"
REGION="${REGION:-us-east-1}"
CUSTOMERS="${CUSTOMERS:-acme-retail globex-fintech}"
export AWS_REGION="$REGION" AWS_DEFAULT_REGION="$REGION"
PY=backend/.venv/bin/python
[ -x "$PY" ] || { echo "missing backend/.venv: cd backend && uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e '.[dev]'"; exit 1; }

echo "== 1/4 pre-flight"; $PY scripts/preflight.py

echo "== 2/4 deploy"
ctx=(-c "model_id=$MODEL_ID")
[ -n "${MEMORY_ID:-}" ] && ctx+=(-c "memory_id=$MEMORY_ID")
for c in $CUSTOMERS; do
  # one stable random ExternalId per customer, kept in .external_ids (gitignored) so redeploys do not rotate it
  f=".external_ids/$c"; mkdir -p .external_ids
  [ -s "$f" ] || { LC_ALL=C tr -dc 'a-z0-9' </dev/urandom | head -c 32 >"$f"; }
  ctx+=(-c "external_id_$c=$(cat "$f")")
done
(cd infra && [ -d .venv ] || { uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt; }
 PATH="$PWD/.venv/bin:$PATH" npx aws-cdk@2 deploy --all --require-approval never "${ctx[@]}")

echo "== 3/4 register customers"; $PY scripts/register_from_stacks.py --region "$REGION"

echo "== 4/4 smoke test"
API=$(aws cloudformation describe-stacks --stack-name NocMsp --query "Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue" --output text)
SECRET=$(aws cloudformation describe-stacks --stack-name NocMsp --query "Stacks[0].Outputs[?OutputKey=='ApiKeySecretArn'].OutputValue" --output text)
KEY=$(aws secretsmanager get-secret-value --secret-id "$SECRET" --query SecretString --output text)
first=${CUSTOMERS%% *}
$PY scripts/smoke_aws.py --api "$API" --key "$KEY" --customer "$first" --resource "$first/$first-orders" --check-model
WEB=$(aws cloudformation describe-stacks --stack-name NocFrontend --query "Stacks[0].Outputs[?OutputKey=='FrontendUrl'].OutputValue" --output text 2>/dev/null || true)
echo "Deployed."
echo "  Frontend (Next.js): ${WEB:-not deployed}"
echo "  Built-in console:   $API/ui/"
echo "  API key is in Secrets Manager: $SECRET   (paste it into the frontend: it is not injected by default)"
