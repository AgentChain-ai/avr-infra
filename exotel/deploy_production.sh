#!/bin/bash
# Exotel Production Deployment Script
# Makes the server accessible for real Exotel calls

echo "🚀 Setting up Exotel integration for production calls..."

# Step 1: Expose server publicly (using ngrok for testing)
echo "1. Installing ngrok for public URL..."
if ! command -v ngrok &> /dev/null; then
    echo "Please install ngrok: https://ngrok.com/download"
    echo "Or use your production domain"
    exit 1
fi

# Step 2: Start ngrok tunnel
echo "2. Starting ngrok tunnel on port 5000..."
ngrok http 5000 --log=stdout > ngrok.log 2>&1 &
NGROK_PID=$!

# Wait for ngrok to start
sleep 3

# Get the public URL
NGROK_URL=$(curl -s http://localhost:4040/api/tunnels | python3 -c "import sys,json; print(json.load(sys.stdin)['tunnels'][0]['public_url'].replace('https://', 'wss://').replace('http://', 'ws://'))" 2>/dev/null)

if [ -z "$NGROK_URL" ]; then
    echo "❌ Failed to get ngrok URL. Check if ngrok is running."
    kill $NGROK_PID 2>/dev/null
    exit 1
fi

echo "✅ Public WebSocket URL: $NGROK_URL"
echo ""
echo "📋 Exotel Dashboard Configuration:"
echo "   WebSocket URL: $NGROK_URL"
echo "   Audio Format: mu-law/PCM"
echo "   Sample Rate: 8000 Hz"
echo "   Channels: 1 (mono)"
echo ""
echo "🎯 Your Exotel server is now ready for real calls!"
echo "   Press Ctrl+C to stop the tunnel"

# Keep script running
trap "echo 'Stopping ngrok...'; kill $NGROK_PID 2>/dev/null; exit 0" INT
wait $NGROK_PID
