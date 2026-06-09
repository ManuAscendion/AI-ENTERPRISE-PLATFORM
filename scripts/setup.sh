#!/usr/bin/env bash
# =============================================================================
# Enterprise AI Decision Intelligence Platform — Dev Setup Script
# Run this once after cloning the repo to set up your local environment
# =============================================================================

set -e

echo "=================================================="
echo " Enterprise AI Platform — Development Setup"
echo "=================================================="

# Check Python version
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
REQUIRED_VERSION="3.10"
echo "✓ Python version: $PYTHON_VERSION (requires >= $REQUIRED_VERSION)"

# Create virtual environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo "✓ Virtual environment created"
else
    echo "✓ Virtual environment already exists"
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
pip install --upgrade pip --quiet

# Install dependencies
echo "Installing dependencies (this may take 2-3 minutes)..."
pip install -r requirements.txt --quiet
echo "✓ Dependencies installed"

# Download spaCy model for Presidio PII detection
echo "Downloading spaCy NER model for PII detection..."
python -m spacy download en_core_web_sm --quiet
echo "✓ spaCy model downloaded"

# Create .env from example if not exists
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "✓ Created .env from .env.example"
    echo ""
    echo "⚠️  IMPORTANT: Edit .env and add your API keys before running!"
    echo "   Required keys:"
    echo "   - ANTHROPIC_API_KEY  → https://console.anthropic.com"
    echo "   - OPENAI_API_KEY     → https://platform.openai.com"
    echo "   - GOOGLE_API_KEY     → https://aistudio.google.com"
    echo "   - GROQ_API_KEY       → https://console.groq.com (free)"
    echo "   - COHERE_API_KEY     → https://cohere.com (free)"
    echo "   - DATABASE_URL       → https://neon.tech (free)"
    echo "   - WEAVIATE_URL       → https://console.weaviate.cloud (free)"
    echo "   - WEAVIATE_API_KEY   → https://console.weaviate.cloud (free)"
    echo "   - LANGFUSE_PUBLIC_KEY → https://cloud.langfuse.com (free)"
    echo "   - LANGFUSE_SECRET_KEY → https://cloud.langfuse.com (free)"
else
    echo "✓ .env file already exists"
fi

# Create uploads directory
mkdir -p uploads
echo "✓ uploads/ directory ready"

# Run database migrations
echo ""
echo "Running database migrations..."
echo "(Make sure DATABASE_URL is set in .env first)"
if grep -q "postgresql" .env 2>/dev/null && ! grep -q "your_neon" .env 2>/dev/null; then
    alembic upgrade head && echo "✓ Database migrations complete" || echo "⚠️  Migration skipped — check DATABASE_URL in .env"
else
    echo "⚠️  Skipping migrations — update DATABASE_URL in .env then run: alembic upgrade head"
fi

echo ""
echo "=================================================="
echo " Setup Complete!"
echo "=================================================="
echo ""
echo "To start the backend:"
echo "  source venv/bin/activate"
echo "  uvicorn backend.main:app --reload --port 8000"
echo ""
echo "To start the frontend (new terminal):"
echo "  source venv/bin/activate"
echo "  streamlit run streamlit_app.py"
echo ""
echo "API docs: http://localhost:8000/docs"
echo "Frontend: http://localhost:8501"
echo ""
