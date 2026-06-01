#!/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
# DriftGuard — Start All Services
# Run: bash start_all.sh
# ─────────────────────────────────────────────────────────────────────────────
set -e
cd "$(dirname "$0")"

echo ""
echo "🛡️  DriftGuard — Booting..."
echo "───────────────────────────────────────────"

# Kill anything already on our ports
lsof -ti tcp:8000 | xargs kill -9 2>/dev/null || true
lsof -ti tcp:8501 | xargs kill -9 2>/dev/null || true
sleep 1

# Activate venv if present
if [ -d ".venv" ]; then
  source .venv/bin/activate 2>/dev/null || true
fi

# 1. Start FastAPI backend
echo "🟢  Starting FastAPI backend on :8000..."
python3 main.py > /tmp/driftguard_backend.log 2>&1 &
BACKEND_PID=$!

# 2. Wait until backend is accepting connections
echo "⏳  Waiting for backend..."
for i in $(seq 1 20); do
  if curl -s http://127.0.0.1:8000/ > /dev/null 2>&1; then
    echo "✅  Backend online."
    break
  fi
  sleep 0.5
done

# 3. Start Streamlit dashboard
echo "🟢  Starting Streamlit dashboard on :8501..."
streamlit run dashboard.py \
  --server.headless true \
  --server.port 8501 \
  > /tmp/driftguard_dashboard.log 2>&1 &
FRONTEND_PID=$!

sleep 3
echo ""
echo "══════════════════════════════════════════"
echo "  ✅  SYSTEM ONLINE"
echo "  🌐  Dashboard      : http://localhost:8501"
echo "  ⚡  Backend        : http://localhost:8000"
echo "  📚  API Docs       : http://localhost:8000/docs"
echo "  📄  Resume Cluster : streamlit run resume_clusterer.py --server.port 8502"
echo "══════════════════════════════════════════"
echo ""
echo "  Press CTRL+C to shut down."
echo ""

# 4. Trap shutdown
cleanup() {
  echo ""
  echo "🔴  Shutting down DriftGuard..."
  kill $BACKEND_PID $FRONTEND_PID 2>/dev/null || true
  exit 0
}
trap cleanup SIGINT SIGTERM

wait
