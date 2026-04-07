#!/bin/bash
# RMAB Framework Setup Script
# This script sets up the RMAB framework environment

set -e  # Exit on error

echo "=========================================="
echo "  RMAB Framework Setup"
echo "  RAG-Multi-Agent-Biocode"
echo "=========================================="
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check Python version
echo "Checking Python version..."
python_version=$(python3 --version 2>&1 | awk '{print $2}')
required_version="3.10"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then 
    echo -e "${RED}Error: Python 3.10+ is required (found $python_version)${NC}"
    exit 1
fi

echo -e "${GREEN}✓ Python version: $python_version${NC}"
echo ""

# Create virtual environment
echo "Creating virtual environment..."
if [ -d "venv" ]; then
    echo -e "${YELLOW}Virtual environment already exists. Removing...${NC}"
    rm -rf venv
fi

python3 -m venv venv
echo -e "${GREEN}✓ Virtual environment created${NC}"
echo ""

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate
echo -e "${GREEN}✓ Virtual environment activated${NC}"
echo ""

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip
echo -e "${GREEN}✓ Pip upgraded${NC}"
echo ""

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt
echo -e "${GREEN}✓ Dependencies installed${NC}"
echo ""

# Create directory structure
echo "Creating directory structure..."
mkdir -p knowledge_base/primitives
mkdir -p knowledge_base/examples
mkdir -p knowledge_base/constraints
mkdir -p chroma_db
mkdir -p logs
mkdir -p tests
echo -e "${GREEN}✓ Directory structure created${NC}"
echo ""

# Download embedding model
echo "Downloading embedding model..."
python3 << EOF
from sentence_transformers import SentenceTransformer
import os

model_name = os.getenv("EMBEDDING_MODEL", "BAAI/bge-large-zh-v1.5")
print(f"Downloading {model_name}...")
model = SentenceTransformer(model_name)
print(f"Model downloaded successfully")
EOF

echo -e "${GREEN}✓ Embedding model downloaded${NC}"
echo ""

# Create .env file if not exists
echo "Setting up environment configuration..."
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo -e "${YELLOW}⚠ Please edit .env file and set your OPENAI_API_KEY${NC}"
else
    echo -e "${GREEN}✓ .env file already exists${NC}"
fi
echo ""

# Run tests
echo "Running tests..."
if [ -f "tests/test_basic.py" ]; then
    python3 -m pytest tests/test_basic.py -v || echo -e "${YELLOW}⚠ Some tests failed${NC}"
else
    echo -e "${YELLOW}⚠ No tests found${NC}"
fi
echo ""

# Print success message
echo "=========================================="
echo -e "${GREEN}  Setup completed successfully!${NC}"
echo "=========================================="
echo ""
echo "Next steps:"
echo ""
echo "1. Edit .env file and set your API keys:"
echo "   nano .env"
echo ""
echo "2. Build the knowledge base:"
echo "   python3 scripts/build_knowledge_base.py"
echo ""
echo "3. Run the interactive demo:"
echo "   python3 src/main.py"
echo ""
echo "4. Or start the API server:"
echo "   python3 src/api.py"
echo ""
echo "For more information, see README.md"
echo ""
