#!/bin/bash
# Startup script for HuggingTrade Server v2

cd "$(dirname "$0")/server"

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# Check for model files
if [ ! -f "cpu_model.pth" ]; then
    echo "Warning: cpu_model.pth not found in server directory"
    echo "Please copy it from the parent directory: cp ../cpu_model.pth ."
fi

if [ ! -f "dataset_params.pt" ]; then
    echo "Warning: dataset_params.pt not found in server directory"
    echo "Please copy it from the parent directory: cp ../dataset_params.pt ."
fi

# Set environment variables if not set
export DATABASE_URL=${DATABASE_URL:-"postgresql://postgres:postgres@localhost:5432/huggingtrade"}
export SECRET_KEY=${SECRET_KEY:-$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')}
export PORT=${PORT:-5000}

# Initialize database
echo "Initializing database..."
python3 ../scripts/setup_db.py

# Start server
echo "Starting server on port $PORT..."
python3 -m server.app

