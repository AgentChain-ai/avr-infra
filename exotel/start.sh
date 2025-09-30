#!/bin/bash

# Exotel Integration Startup Script
# =================================
# Quick startup script for Exotel WebSocket server

set -e

echo "🚀 Starting Exotel Integration for AVR System..."

# Check if .env file exists
if [ ! -f "../.env" ]; then
    echo "❌ .env file not found in parent directory"
    echo "💡 Please copy .env.example to .env and configure your API keys"
    exit 1
fi

# Load environment variables
source ../.env

# Validate required variables - Pipeline mode is default
MODE=${EXOTEL_MODE:-pipeline}

if [ "$MODE" = "pipeline" ] || [ -z "$EXOTEL_MODE" ]; then
    if [ -z "$DEEPGRAM_API_KEY" ] || [ -z "$OPENAI_API_KEY" ]; then
        echo "❌ DEEPGRAM_API_KEY and OPENAI_API_KEY are required for pipeline mode"
        echo "💡 Please set both API keys in your .env file"
        exit 1
    fi
fi

if [ "$MODE" = "openai-realtime" ] && [ -z "$OPENAI_API_KEY" ]; then
    echo "❌ OPENAI_API_KEY is required for OpenAI Realtime mode"
    echo "💡 Please set OPENAI_API_KEY in your .env file"
    exit 1
fi

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running"
    echo "💡 Please start Docker and try again"
    exit 1
fi

# Determine which services to start - Pipeline mode is default
MODE=${EXOTEL_MODE:-pipeline}
echo "🤖 AI Mode: $MODE"
echo "💰 Cost-effective pipeline mode with Deepgram ASR + OpenAI LLM + Deepgram TTS"

case $MODE in
    "pipeline"|"")
        echo "🔄 Starting Exotel server with ASR/LLM/TTS pipeline..."
        docker compose -f ../docker-compose-exotel.yml up --build
        ;;
    "openai-realtime")
        echo "🔄 Starting Exotel server with OpenAI Realtime API..."
        echo "⚠️  Note: This is more expensive than pipeline mode"
        EXOTEL_MODE=openai-realtime docker compose -f ../docker-compose-exotel.yml up --build avr-exotel-server
        ;;
    "echo")
        echo "🔄 Starting Exotel server in echo mode (testing)..."
        EXOTEL_MODE=echo docker compose -f ../docker-compose-exotel.yml up --build avr-exotel-server
        ;;
    *)
        echo "❌ Invalid EXOTEL_MODE: $MODE"
        echo "💡 Valid modes: pipeline (default), openai-realtime, echo"
        exit 1
        ;;
esac
