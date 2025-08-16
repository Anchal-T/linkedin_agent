#!/bin/bash

# Start LinkedIn Agent

echo "Starting LinkedIn Agent..."

# Start backend
echo "Starting backend server..."
cd backend

# Activate virtual environment
if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "win32" ]]; then
    source venv/Scripts/activate
else
    source venv/bin/activate
fi

# Load environment variables
if [ -f .env ]; then
    export $(cat .env | xargs)
fi

# Start Flask app in background
python app.py &
BACKEND_PID=$!

echo "Backend started on http://localhost:5000"
echo "Backend PID: $BACKEND_PID"

# Go back to root directory
cd ..

# Start frontend (simple HTTP server)
echo "Starting frontend server..."
cd frontend

# Check if Python 3 is available
if command -v python3 &> /dev/null; then
    python3 -m http.server 8080 &
elif command -v python &> /dev/null; then
    python -m http.server 8080 &
else
    echo "Error: Python not found. Please install Python to serve the frontend."
    kill $BACKEND_PID
    exit 1
fi

FRONTEND_PID=$!

echo "Frontend started on http://localhost:8080"
echo "Frontend PID: $FRONTEND_PID"

echo ""
echo "LinkedIn Agent is running!"
echo "Frontend: http://localhost:8080"
echo "Backend API: http://localhost:5000"
echo ""
echo "Press Ctrl+C to stop both servers"

# Function to cleanup on exit
cleanup() {
    echo ""
    echo "Stopping servers..."
    kill $BACKEND_PID 2>/dev/null
    kill $FRONTEND_PID 2>/dev/null
    echo "Servers stopped."
    exit 0
}

# Set trap to cleanup on exit
trap cleanup SIGINT SIGTERM

# Wait for background processes
wait
