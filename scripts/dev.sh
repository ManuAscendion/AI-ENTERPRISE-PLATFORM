#!/usr/bin/env bash
# =============================================================================
# Start both FastAPI backend and Streamlit frontend in development mode
# Run from repo root: bash scripts/dev.sh
# =============================================================================

set -e

# Activate venv if it exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Check .env exists
if [ ! -f ".env" ]; then
    echo "❌ .env not found. Run scripts/setup.sh first."
    exit 1
fi

echo "Starting Enterprise AI Platform in development mode..."
echo ""

# Kill any existing processes on the ports
lsof -ti:8000 | xargs kill -9 2>/dev/null || true
lsof -ti:8501 | xargs kill -9 2>/dev/null || true

# Start FastAPI backend in background
echo "🚀 Starting FastAPI backend on http://localhost:8000 ..."
uvicorn backend.main:app --reload --port 8000 --log-level info &
BACKEND_PID=$!

# Wait for backend to be ready
echo "Waiting for backend to be ready..."
for i in {1..30}; do
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo "✓ Backend is ready"
        break
    fi
    sleep 1
done

# Start Streamlit frontend
echo "🎨 Starting Streamlit frontend on http://localhost:8501 ..."
streamlit run streamlit_app.py --server.port 8501 &
FRONTEND_PID=$!

echo ""
echo "=================================================="
echo " Both services running!"
echo "=================================================="
echo " Backend API:  http://localhost:8000"
echo " API Docs:     http://localhost:8000/docs"
echo " Frontend:     http://localhost:8501"
echo ""
echo " Press Ctrl+C to stop both services"
echo "=================================================="

# Wait and cleanup on exit
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo 'Services stopped.'" EXIT
wait $BACKEND_PID $FRONTEND_PID
