#!/bin/bash

# LinkedIn Agent - Local Backend Setup

echo "Setting up LinkedIn Agent with local backend..."

# Check if Python is installed
if ! command -v python &> /dev/null; then
    echo "Error: Python is not installed. Please install Python 3.7+ and try again."
    exit 1
fi

# Create virtual environment for backend
echo "Creating Python virtual environment..."
cd backend
python -m venv venv

# Activate virtual environment (Windows)
if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "win32" ]]; then
    source venv/Scripts/activate
else
    source venv/bin/activate
fi

# Install dependencies
echo "Installing Python dependencies..."
pip install -r requirements.txt

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "Please edit backend/.env and add your GOOGLE_API_KEY"
fi

echo ""
echo "Setup complete!"
echo ""
echo "To start the application:"
echo "1. Edit backend/.env and add your GOOGLE_API_KEY"
echo "2. Run: ./start.sh"
