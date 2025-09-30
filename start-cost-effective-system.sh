#!/bin/bash

echo "💰 Setting up Cost-Effective AVR System"
echo "========================================"
echo ""
echo "This setup uses:"
echo "📞 Deepgram ASR (Speech Recognition) - ~$0.004/minute"
echo "🤖 OpenAI GPT-4o-mini (Text Generation) - ~$0.003/1K tokens"
echo "🎤 Deepgram TTS (Text-to-Speech) - ~$0.015/1K characters"
echo ""
echo "💵 Total estimated cost: ~$0.02-0.05/minute vs $0.30+/minute for Realtime"
echo ""

# Load environment variables
if [ -f .env ]; then
    echo "📋 Loading environment variables from .env..."
    set -a && source .env && set +a
fi

# Check required API keys
echo "🔑 Checking API Keys:"
echo "======================================"

if [ -z "$OPENAI_API_KEY" ]; then
    echo "❌ OPENAI_API_KEY is not set!"
    MISSING_KEYS=true
else
    echo "✅ OPENAI_API_KEY is set"
fi

if [ -z "$DEEPGRAM_API_KEY" ]; then
    echo "❌ DEEPGRAM_API_KEY is not set!"
    echo "   Get one free at: https://console.deepgram.com/"
    echo "   $200 free credits = ~10,000 minutes of usage"
    MISSING_KEYS=true
else
    echo "✅ DEEPGRAM_API_KEY is set"
fi

if [ "$MISSING_KEYS" = true ]; then
    echo ""
    echo "🔧 To set up missing keys:"
    echo "1. Get Deepgram API key: https://console.deepgram.com/"
    echo "2. Add to .env file:"
    echo "   echo 'DEEPGRAM_API_KEY=your-deepgram-key' >> .env"
    echo "3. Or export directly:"
    echo "   export DEEPGRAM_API_KEY='your-key'"
    echo ""
    exit 1
fi

echo ""
echo "🚀 Starting Cost-Effective AVR System..."

# Stop any existing services
docker compose -f docker-compose-openai-realtime.yml down 2>/dev/null
docker compose -f docker-compose-complete.yml down 2>/dev/null

# Start the cost-effective system
docker compose -f docker-compose-openai.yml up -d

echo ""
echo "⏳ Waiting for services to start..."
sleep 10

echo ""
echo "📊 Service Status:"
docker compose -f docker-compose-openai.yml ps

echo ""
echo "🎉 Cost-Effective AVR System is running!"
echo ""
echo "📋 Configuration:"
echo "   🎤 ASR: Deepgram Nova-2 (Hindi)"
echo "   🤖 LLM: OpenAI GPT-4o-mini"
echo "   🗣️  TTS: Deepgram (Hindi)"
echo "   💬 Language: Hindi (हिंदी)"
echo ""
echo "🧪 Test Call:"
echo "   docker exec avr-asterisk asterisk -x \"channel originate PJSIP/1000 extension 5001@demo\""
echo ""
echo "📈 Monitor Usage:"
echo "   - Deepgram Console: https://console.deepgram.com/"
echo "   - OpenAI Usage: https://platform.openai.com/usage"
