#!/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
# DriftGuard — Demo: Fire test payloads at the running backend
# Requires: backend running on :8000  (run start_all.sh first)
# ─────────────────────────────────────────────────────────────────────────────
cd "$(dirname "$0")"

# Activate venv if present
if [ -d ".venv" ]; then
  source .venv/bin/activate 2>/dev/null || true
fi

B="http://127.0.0.1:8000"

# ── Health check ──────────────────────────────────────────────────────────────
echo "⏳  Waiting for backend..."
until curl -s $B/ > /dev/null 2>&1; do sleep 0.5; done
echo "✅  Backend online. Firing demo scenarios..."
echo ""

# ── GitHub PR Webhooks ────────────────────────────────────────────────────────
echo "═══ GitHub PR Webhooks ═══"

echo "  [1/4] Authentic PR — human engineer shorthand..."
curl -s -X POST $B/webhook \
  -H "Content-Type: application/json" \
  -H "X-GitHub-Event: pull_request" \
  -d '{
    "action": "opened",
    "pull_request": {
      "number": 101,
      "body": "Fixed the race condition in the auth token refresh cycle. Added a mutex lock and bumped the timeout from 2s to 5s. Resolves #88.",
      "diff_url": "'"$B"'/mock-diff/human",
      "user": {"login": "alice_dev"}
    },
    "repository": {"full_name": "acme/api"}
  }' | python3 -c "import sys,json; r=json.load(sys.stdin); print(f'  → PR #{r.get(\"pr\")} accepted')"

echo "  [2/4] Authentic PR — refactor..."
curl -s -X POST $B/webhook \
  -H "Content-Type: application/json" \
  -H "X-GitHub-Event: pull_request" \
  -d '{
    "action": "opened",
    "pull_request": {
      "number": 102,
      "body": "Refactored payment gateway module. Replaced callback hell with async/await. Dead code pruned. Tests pass.",
      "diff_url": "'"$B"'/mock-diff/human",
      "user": {"login": "bob_eng"}
    },
    "repository": {"full_name": "acme/payments"}
  }' | python3 -c "import sys,json; r=json.load(sys.stdin); print(f'  → PR #{r.get(\"pr\")} accepted')"

echo "  [3/4] SLOP PR — AI boilerplate detected..."
curl -s -X POST $B/webhook \
  -H "Content-Type: application/json" \
  -H "X-GitHub-Event: pull_request" \
  -d '{
    "action": "opened",
    "pull_request": {
      "number": 103,
      "body": "Furthermore it is important to note that we should leverage our synergies. Consequently we need to optimize our holistic approach. Moreover we should align our core competencies. In addition we must ensure a paradigm shift toward optimization.",
      "diff_url": "'"$B"'/mock-diff/slop",
      "user": {"login": "bot_writer"}
    },
    "repository": {"full_name": "acme/frontend"}
  }' | python3 -c "import sys,json; r=json.load(sys.stdin); print(f'  → PR #{r.get(\"pr\")} accepted (DRIFT logged)')"

echo "  [4/4] Authentic PR — hotfix..."
curl -s -X POST $B/webhook \
  -H "Content-Type: application/json" \
  -H "X-GitHub-Event: pull_request" \
  -d '{
    "action": "opened",
    "pull_request": {
      "number": 104,
      "body": "hotfix: prod crash on null user.nickname — added guard before profile render. Cherry-pick from staging.",
      "diff_url": "'"$B"'/mock-diff/human",
      "user": {"login": "carol_sre"}
    },
    "repository": {"full_name": "acme/api"}
  }' | python3 -c "import sys,json; r=json.load(sys.stdin); print(f'  → PR #{r.get(\"pr\")} accepted')"

echo ""

# ── Slack Messages ────────────────────────────────────────────────────────────
echo "═══ Slack Comms ═══"

echo "  [1/3] Authentic Slack message..."
curl -s -X POST $B/slack-webhook \
  -H "Content-Type: application/json" \
  -d '{"type":"message","text":"PR #44 is blocking the deploy — traced it to the async queue flush timing. I will revert the chunk size change tonight.","user":"U_carol"}' \
  | python3 -c "import sys,json; r=json.load(sys.stdin); print(f'  → status: {r[\"status\"]}')"

echo "  [2/3] SLOP Slack message — AI-generated comms..."
curl -s -X POST $B/slack-webhook \
  -H "Content-Type: application/json" \
  -d '{"type":"message","text":"Team please note that we need to leverage our synergies to optimize the holistic paradigm. Consequently we must moreover delve into comprehensive solution sets for our core deliverable outputs going forward.","user":"U_marketing_bot"}' \
  | python3 -c "import sys,json; r=json.load(sys.stdin); print(f'  → status: {r[\"status\"]} (flagged={r[\"flagged\"]})')"

echo "  [3/3] Authentic Slack message..."
curl -s -X POST $B/slack-webhook \
  -H "Content-Type: application/json" \
  -d '{"type":"message","text":"Merged the DB migration — ran it on staging, 0 errors. Prod deploy window is 10pm UTC.","user":"U_devops"}' \
  | python3 -c "import sys,json; r=json.load(sys.stdin); print(f'  → status: {r[\"status\"]}')"

echo ""

# ── Docs Scanner ──────────────────────────────────────────────────────────────
echo "═══ Docs Scanner ═══"
python3 docs_scanner.py --target . 2>&1 | tail -20

echo ""

# ── Evaluate ──────────────────────────────────────────────────────────────────
echo "═══ Model Evaluation ═══"
python3 evaluate.py

echo ""
echo "══════════════════════════════════════════"
echo "  ✅  Demo complete!"
echo "  👉  Open http://localhost:8501 to see your dashboard"
echo "══════════════════════════════════════════"
