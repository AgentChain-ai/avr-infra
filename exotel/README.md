# Exotel Integration for AVR System

This guide shows you how to integrate Exotel's voice streaming platform with your AVR (Agent Voice Response) system. The integration supports both OpenAI Realtime API and traditional ASR/LLM/TTS pipeline approaches.

## 🎯 Overview

The Exotel integration provides:
- **WebSocket Server**: Handles Exotel's voice streaming protocol
- **Dual AI Modes**: OpenAI Realtime API or ASR+LLM+TTS pipeline
- **Audio Format Handling**: Converts between Exotel (mu-law/PCM) and AVR formats
- **Context Integration**: Fetches personalized context from Akash Institute API
- **Authentication**: Basic Auth and IP whitelisting support
- **Real-time Monitoring**: Webhook notifications for call events

## Quick Start (Pipeline Mode - Recommended)

1. **Validate pipeline services are ready:**
   ```bash
   python3 exotel/test_pipeline.py
   ```

2. **Start the pipeline services:**
   ```bash
   docker-compose -f docker-compose-exotel.yml up
   ```

3. **Configure Exotel dashboard:**
   - Set WebSocket URL: `ws://your-domain:5000`
   - Enable voice streaming
   - Set audio format to mu-law/PCM

4. **Test the integration:**
   ```bash
   python3 exotel/test_client.py
   ```

## 🔧 Exotel Configuration

### WebSocket URL Setup

In your Exotel dashboard, configure the Voicebot Applet with:

#### Production URLs:
```
# Pipeline Mode (Default - Cost Effective)
wss://your-domain.com:5000

# With sample rate parameters  
wss://your-domain.com:5000?sample-rate=16000

# OpenAI Realtime Mode (Higher Cost Alternative)
wss://your-domain.com:5000  # Same endpoint, different EXOTEL_MODE
```

#### Development URLs (with ngrok):
```bash
# Install and setup ngrok
ngrok http 5000

# Use the ngrok URL in Exotel
wss://abc123.ngrok-free.app
```

### Exotel Applet Settings

1. **Applet Type**: Voicebot Applet (for bidirectional streaming)
2. **URL**: Your WebSocket endpoint
3. **Authentication**: Configure if `EXOTEL_ENABLE_AUTH=true`
4. **Custom Parameters**: 
   ```
   student_id=12345&campaign_id=anthe_2024
   ```
5. **Media Format**: 
   - Encoding: mulaw
   - Sample Rate: 8000Hz (default), 16000Hz, or 24000Hz
   - Channels: 1 (mono)

## 🎵 Audio Format Support

The integration automatically handles audio format conversions:

### Exotel → AVR
- **Input**: Exotel mu-law (8kHz) or PCM16 (16kHz/24kHz), base64 encoded
- **Processing**: Converts to format required by AI provider
- **Output**: Sends to OpenAI Realtime API or ASR service

### AVR → Exotel  
- **Input**: Response audio from AI provider
- **Processing**: Converts to Exotel-compatible format
- **Output**: mu-law or PCM16, base64 encoded

### Supported Sample Rates
- **8kHz**: Traditional telephony quality (default)
- **16kHz**: High quality (recommended)
- **24kHz**: Premium quality

## 🤖 AI Provider Modes

### Pipeline Mode (Default - Recommended)
- **Best for**: Cost optimization and production use
- **Components**: Deepgram ASR + OpenAI LLM + Deepgram TTS
- **Cost**: ~$0.02-0.05 per minute (15x cheaper than Realtime)
- **Languages**: Hindi support with configurable models
- **Features**: Flexible, scalable, cost-effective

### OpenAI Realtime Mode (Alternative)
- **Best for**: Prototyping and testing
- **Features**: Built-in VAD, interruption handling, streaming audio
- **Cost**: ~$0.30+ per minute
- **Languages**: Multi-language support including Hindi
- **Note**: Significantly more expensive than pipeline mode

### Echo Mode
- **Best for**: Testing and development
- **Function**: Echoes back received audio
- **Cost**: Free
- **Use case**: Verify connectivity and audio flow

## 🔐 Authentication & Security

### Basic Authentication
```bash
# Enable in .env
EXOTEL_ENABLE_AUTH=true
EXOTEL_API_KEY=your-api-key
EXOTEL_API_TOKEN=your-api-token

# Configure WebSocket URL in Exotel
wss://API_KEY:API_TOKEN@your-domain.com:5000
```

### IP Whitelisting
```bash
# Add Exotel IPs to .env
EXOTEL_ALLOWED_IPS=203.0.113.1,203.0.113.2,203.0.113.3

# Contact hello@exotel.com for their IP ranges
```

## 📊 Monitoring & Webhooks

### Call Event Webhooks

The system sends webhook notifications for:
- **call_started**: When call begins
- **call_ended**: When call completes
- **error_occurred**: When errors happen

Webhook payload example:
```json
{
  "session_id": "exotel_1640995200_abc123",
  "stream_sid": "stream_12345",
  "call_sid": "call_67890", 
  "event_type": "call_ended",
  "timestamp": "2024-01-15T10:30:00Z",
  "duration": 45.6,
  "sample_rate": 8000,
  "context": {
    "student_id": "12345",
    "system_message": "नमस्ते! मैं अकाश इंस्टिट्यूट से हूं..."
  }
}
```

### Logs and Monitoring

```bash
# View real-time logs
docker-compose -f docker-compose-exotel.yml logs -f avr-exotel-server

# Monitor specific events
docker-compose -f docker-compose-exotel.yml logs avr-exotel-server | grep "MEDIA\|CLEAR\|DTMF"
```

## 🧪 Testing & Development

### Test Client Usage

```bash
cd exotel/

# Basic connectivity test
python3 test_client.py ws://localhost:5000

# Test with different parameters
python3 test_client.py ws://localhost:5000 \
  --with-audio \
  --student-id=12345 \
  --sample-rate=16000

# Test production endpoint
python3 test_client.py wss://your-domain.com:5000 --with-audio
```

### Testing Scenarios

1. **Connection Test**: Verify WebSocket connectivity
2. **Audio Flow**: Test bidirectional audio streaming  
3. **Context Integration**: Test student context fetching
4. **Interruption Handling**: Test CLEAR event processing
5. **DTMF Processing**: Test keypad input handling
6. **Multi-rate Support**: Test different sample rates

### Development Workflow

```bash
# 1. Start Akash API (for context)
cd akash-outreach/
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# 2. Start Exotel server (development mode)
cd exotel/
python3 server.py

# 3. Test with ngrok (for Exotel integration)
ngrok http 5000

# 4. Configure Exotel dashboard with ngrok URL
# 5. Make test calls through Exotel
```

## 🚀 Production Deployment

### Docker Deployment
```bash
# Build and deploy
docker-compose -f docker-compose-exotel.yml build
docker-compose -f docker-compose-exotel.yml up -d

# Check status
docker-compose -f docker-compose-exotel.yml ps
```

### Load Balancer Configuration

For high availability, use a load balancer:

```nginx
upstream exotel_backend {
    server localhost:5000;
    server localhost:5001;
}

server {
    listen 443 ssl;
    server_name your-domain.com;
    
    location / {
        proxy_pass http://exotel_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

### Environment Variables for Production
```bash
# Production .env example - Pipeline Mode (Cost Effective)
EXOTEL_MODE=pipeline
EXOTEL_HOST=0.0.0.0
EXOTEL_PORT=5000
EXOTEL_ENABLE_AUTH=true

# Pipeline APIs
DEEPGRAM_API_KEY=YOUR_DEEPGRAM_API_KEY
OPENAI_API_KEY=sk-proj-...
OPENAI_MODEL=gpt-4o-mini

CONTEXT_API_URL=https://your-api-domain.com/api/v1
WEBHOOK_URL=https://your-api-domain.com/api/webhooks/exotel-events

EXOTEL_API_KEY=your-production-key
EXOTEL_API_TOKEN=your-production-token
EXOTEL_ALLOWED_IPS=203.0.113.1,203.0.113.2

EXOTEL_SAMPLE_RATES=8000,16000,24000
```

## 🛠️ Troubleshooting

### Common Issues

1. **Connection Refused**
   ```bash
   # Check if server is running
   docker-compose -f docker-compose-exotel.yml ps
   
   # Check ports
   netstat -tlnp | grep 5000
   ```

2. **Authentication Failures**
   ```bash
   # Verify credentials
   echo $EXOTEL_API_KEY
   echo $EXOTEL_API_TOKEN
   
   # Check IP whitelist
   curl -s ifconfig.me  # Get your IP
   ```

3. **Audio Issues**
   ```bash
   # Check OpenAI API key
   curl -H "Authorization: Bearer $OPENAI_API_KEY" \
        https://api.openai.com/v1/models
   
   # Test audio conversion
   python3 -c "import audioop; print('Audio conversion available')"
   ```

4. **Context API Issues**
   ```bash
   # Test context API
   curl http://localhost:8000/api/v1/context/openai-system-instructions?student_id=12345
   ```

### Debug Mode

Enable debug logging:
```bash
# Set log level in .env
LOG_LEVEL=DEBUG

# Or set environment variable
export LOG_LEVEL=DEBUG
python3 server.py
```

## 📚 Integration Examples

### Akash Institute Context Integration

The system automatically fetches personalized context:

```python
# Automatic context fetching
GET /api/v1/context/openai-system-instructions?student_id=12345

# Response used for AI instructions
{
  "system_message": "नमस्ते! मैं अकाश इंस्टिट्यूट से हूं। आपकी शिक्षा संबंधी जरूरतों में आपकी कैसे मदद कर सकता हूं?",
  "student_name": "राहुल शर्मा",
  "student_class": "10th",
  "subjects": ["Mathematics", "Physics", "Chemistry"]
}
```

### Custom Parameters in Exotel

Pass custom parameters through Exotel URL:
```
wss://your-domain.com:5000?student_id=12345&campaign_id=anthe_2024&priority=high
```

These are automatically extracted and used for context fetching.

## 🔗 API Reference

### WebSocket Events

#### Incoming Events (from Exotel)
- `connected`: Connection established
- `start`: Call started with metadata
- `media`: Audio data packets
- `clear`: Interrupt current response
- `mark`: Audio boundary markers
- `dtmf`: Keypad digit pressed
- `stop`: Call ended

#### Outgoing Events (to Exotel)  
- `media`: Audio response data
- `clear`: Clear acknowledgment
- `mark`: Mark acknowledgment
- `dtmf`: DTMF acknowledgment

### Environment Variables Reference

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `EXOTEL_MODE` | AI mode (openai-realtime/pipeline/echo) | openai-realtime | No |
| `EXOTEL_HOST` | Server bind address | 0.0.0.0 | No |
| `EXOTEL_PORT` | Server port | 5000 | No |
| `OPENAI_API_KEY` | OpenAI API key | - | Yes (realtime mode) |
| `OPENAI_MODEL` | OpenAI model | gpt-4o-realtime-preview | No |
| `DEEPGRAM_API_KEY` | Deepgram API key | - | Yes (pipeline mode) |
| `CONTEXT_API_URL` | Akash context API URL | http://localhost:8000/api/v1 | No |
| `WEBHOOK_URL` | Webhook notification URL | - | No |
| `EXOTEL_ENABLE_AUTH` | Enable authentication | false | No |
| `EXOTEL_ALLOWED_IPS` | Comma-separated IP whitelist | - | No |

## 🤝 Support & Contributing

### Getting Help
- 📚 Check this documentation first
- 🐛 Report issues on GitHub
- 💬 Join our Discord community
- 📧 Email support for urgent issues

### Contributing
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if needed
5. Submit a pull request

### License
This integration is part of the AVR Infrastructure project and follows the same licensing terms.

---

**🎉 Your Exotel integration is now ready!** 

Configure your Exotel dashboard with the WebSocket URL and start making intelligent voice calls with your AVR system.
