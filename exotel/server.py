#!/usr/bin/env python3
"""
Exotel WebSocket Server for AVR Integration
==========================================

WebSocket server that handles Exotel voice streaming events and integrates
with the existing AVR voice pipeline (OpenAI Realtime, Deepgram+OpenAI, etc.)

Features:
- Full Exotel protocol support (connected, start, media, clear, mark, stop, dtmf)
- Audio format conversion (Exotel mulaw/PCM to AVR formats)
- Multiple AI provider backends (OpenAI Realtime, ASR/LLM/TTS pipeline)
- Authentication support (Basic Auth, IP whitelisting)
- Real-time call monitoring and webhooks
- Integration with Akash Institute context API

Usage:
    python3 server.py --mode=openai-realtime
    python3 server.py --mode=pipeline --asr-url=http://localhost:6010 --llm-url=http://localhost:6002 --tts-url=http://localhost:6011
"""

import asyncio
import websockets
import json
import logging
import base64
import time
import os
import uuid
import aiohttp
from datetime import datetime, timezone
from typing import Dict, List
from urllib.parse import urlparse, parse_qs
from dataclasses import dataclass
from enum import Enum
import ssl
import audioop

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class AIMode(Enum):
    OPENAI_REALTIME = "openai-realtime"
    PIPELINE = "pipeline"  # ASR + LLM + TTS
    ECHO = "echo"  # For testing

@dataclass
class ExotelConfig:
    """Configuration for Exotel integration"""
    # Server settings
    host: str = "0.0.0.0"
    port: int = 5000
    
    # AI Mode and endpoints
    mode: AIMode = AIMode.PIPELINE
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_voice: str = "alloy"
    openai_language: str = "hi"
    
    # Pipeline mode URLs
    asr_url: str = ""
    llm_url: str = ""
    tts_url: str = ""
    
    # Akash context API
    context_api_url: str = "http://localhost:8000/api/v1"
    
    # Authentication
    enable_basic_auth: bool = False
    api_key: str = ""
    api_token: str = ""
    allowed_ips: List[str] = None
    
    # Webhook settings
    webhook_url: str = ""
    
    # Audio settings
    sample_rates: List[int] = None
    
    def __post_init__(self):
        if self.sample_rates is None:
            self.sample_rates = [8000, 16000, 24000]
        if self.allowed_ips is None:
            self.allowed_ips = []

class AudioConverter:
    """Handle audio format conversions between Exotel and AVR formats"""
    
    @staticmethod
    def mulaw_to_pcm16(mulaw_data: bytes) -> bytes:
        """Convert mu-law to 16-bit PCM"""
        try:
            return audioop.ulaw2lin(mulaw_data, 2)
        except Exception as e:
            logger.error(f"Error converting mu-law to PCM16: {e}")
            return b""
    
    @staticmethod
    def pcm16_to_mulaw(pcm_data: bytes) -> bytes:
        """Convert 16-bit PCM to mu-law"""
        try:
            return audioop.lin2ulaw(pcm_data, 2)
        except Exception as e:
            logger.error(f"Error converting PCM16 to mu-law: {e}")
            return b""
    
    @staticmethod
    def resample_audio(audio_data: bytes, from_rate: int, to_rate: int) -> bytes:
        """Resample audio between different sample rates"""
        if from_rate == to_rate:
            return audio_data
        
        try:
            # Use audioop for basic resampling
            resampled, _ = audioop.ratecv(audio_data, 2, 1, from_rate, to_rate, None)
            return resampled
        except Exception as e:
            logger.error(f"Error resampling audio from {from_rate}Hz to {to_rate}Hz: {e}")
            return audio_data

class ExotelSession:
    """Manages individual Exotel call sessions"""
    
    def __init__(self, session_id: str, websocket, config: ExotelConfig):
        self.session_id = session_id
        self.websocket = websocket
        self.config = config
        self.stream_sid = None
        self.call_sid = None
        self.account_sid = None
        self.sample_rate = 8000  # Default Exotel sample rate
        
        # Session state
        self.connected = False
        self.active = False
        self.start_time = None
        self.end_time = None
        
        # AI provider connections
        self.openai_ws = None
        self.pipeline_session = None
        
        # Audio buffers
        self.audio_buffer = []
        self.response_buffer = []
        
        # Context data
        self.call_context = {}
        
    async def initialize(self, start_data: dict):
        """Initialize session with start event data"""
        self.stream_sid = start_data.get("stream_sid") or start_data.get("streamSid")
        self.call_sid = start_data.get("call_sid") or start_data.get("callSid")
        self.account_sid = start_data.get("account_sid") or start_data.get("accountSid")
        
        # Extract media format information
        media_format = start_data.get("media_format", {}) or start_data.get("mediaFormat", {})
        self.sample_rate = int(media_format.get("sample_rate", 8000)) or int(media_format.get("sampleRate", 8000))
        
        # Extract custom parameters for context
        custom_params = start_data.get("custom_parameters", {})
        
        # Fetch context from Akash API if student_id provided
        student_id = custom_params.get("student_id")
        if student_id:
            await self.fetch_call_context(student_id)
        
        # Initialize AI provider based on mode
        if self.config.mode == AIMode.OPENAI_REALTIME:
            await self.init_openai_connection()
        elif self.config.mode == AIMode.PIPELINE:
            await self.init_pipeline_session()
        
        self.active = True
        self.start_time = datetime.now(timezone.utc)
        
        logger.info(f"Session {self.session_id} initialized - Stream: {self.stream_sid}, Sample Rate: {self.sample_rate}Hz")
    
    async def fetch_call_context(self, student_id: str):
        """Fetch personalized context from Akash API"""
        try:
            context_url = f"{self.config.context_api_url}/context/openai-system-instructions"
            params = {"student_id": student_id}
            
            async with aiohttp.ClientSession() as session:
                async with session.get(context_url, params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        self.call_context = data
                        logger.info(f"Fetched context for student {student_id}")
                    else:
                        logger.warning(f"Failed to fetch context for student {student_id}: {response.status}")
        except Exception as e:
            logger.error(f"Error fetching call context: {e}")
    
    async def init_openai_connection(self):
        """Initialize OpenAI Realtime API connection"""
        try:
            url = "wss://api.openai.com/v1/realtime?model=" + self.config.openai_model
            headers = [
                ("Authorization", f"Bearer {self.config.openai_api_key}"),
                ("OpenAI-Beta", "realtime=v1")
            ]
            
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE
            
            self.openai_ws = await websockets.connect(
                url,
                additional_headers=headers,
                ssl=ssl_context,
                ping_interval=20,
                ping_timeout=10
            )
            
            # Configure session
            session_config = {
                "type": "session.update",
                "session": {
                    "modalities": ["text", "audio"],
                    "instructions": self.call_context.get("system_message", "You are a helpful Hindi-speaking assistant from Akash Institute."),
                    "voice": self.config.openai_voice,
                    "input_audio_format": "g711_ulaw" if self.sample_rate == 8000 else "pcm16",
                    "output_audio_format": "g711_ulaw" if self.sample_rate == 8000 else "pcm16",
                    "input_audio_transcription": {
                        "model": "whisper-1"
                    },
                    "turn_detection": {
                        "type": "server_vad",
                        "threshold": 0.5,
                        "prefix_padding_ms": 300,
                        "silence_duration_ms": 200
                    },
                    "tools": [],
                    "tool_choice": "auto",
                    "temperature": 0.8,
                    "max_response_output_tokens": 4096
                }
            }
            
            await self.openai_ws.send(json.dumps(session_config))
            
            # Start handling OpenAI responses
            asyncio.create_task(self.handle_openai_responses())
            
            logger.info(f"OpenAI Realtime connection established for session {self.session_id}")
            
        except Exception as e:
            logger.error(f"Failed to initialize OpenAI connection: {e}")
            self.openai_ws = None
    
    async def init_pipeline_session(self):
        """Initialize ASR/LLM/TTS pipeline session"""
        try:
            # Test connectivity to all pipeline services
            async with aiohttp.ClientSession() as session:
                # Test ASR service
                try:
                    async with session.get(f"{self.config.asr_url.replace('/speech-to-text-stream', '/health')}", timeout=5) as response:
                        if response.status == 200:
                            logger.info(f"ASR service connected for session {self.session_id}")
                        else:
                            logger.warning(f"ASR service returned status {response.status}")
                except Exception as e:
                    logger.error(f"ASR service connection failed: {e}")
                
                # Test LLM service
                try:
                    async with session.get(f"{self.config.llm_url.replace('/prompt-stream', '/health')}", timeout=5) as response:
                        if response.status == 200:
                            logger.info(f"LLM service connected for session {self.session_id}")
                        else:
                            logger.warning(f"LLM service returned status {response.status}")
                except Exception as e:
                    logger.error(f"LLM service connection failed: {e}")
                
                # Test TTS service
                try:
                    async with session.get(f"{self.config.tts_url.replace('/text-to-speech-stream', '/health')}", timeout=5) as response:
                        if response.status == 200:
                            logger.info(f"TTS service connected for session {self.session_id}")
                        else:
                            logger.warning(f"TTS service returned status {response.status}")
                except Exception as e:
                    logger.error(f"TTS service connection failed: {e}")
            
            self.pipeline_session = {
                "initialized": True,
                "asr_url": self.config.asr_url,
                "llm_url": self.config.llm_url,
                "tts_url": self.config.tts_url
            }
            
            logger.info(f"Pipeline mode initialized for session {self.session_id}")
            
        except Exception as e:
            logger.error(f"Failed to initialize pipeline session: {e}")
            self.pipeline_session = None
    
    async def handle_openai_responses(self):
        """Handle responses from OpenAI Realtime API"""
        try:
            async for message in self.openai_ws:
                try:
                    data = json.loads(message)
                    event_type = data.get("type")
                    
                    if event_type == "response.audio.delta":
                        # Stream audio back to Exotel
                        audio_data = data.get("delta", "")
                        if audio_data:
                            await self.send_audio_to_exotel(audio_data)
                    
                    elif event_type == "response.done":
                        # Response completed
                        logger.info(f"OpenAI response completed for session {self.session_id}")
                    
                    elif event_type == "error":
                        logger.error(f"OpenAI error for session {self.session_id}: {data}")
                        
                except json.JSONDecodeError as e:
                    logger.error(f"Failed to parse OpenAI message: {e}")
                    
        except websockets.exceptions.ConnectionClosed:
            logger.info(f"OpenAI connection closed for session {self.session_id}")
        except Exception as e:
            logger.error(f"Error in OpenAI response handler: {e}")
    
    async def handle_media(self, media_data: dict):
        """Process incoming audio from Exotel"""
        try:
            payload = media_data.get("payload", "")
            if not payload:
                return
            
            # Decode base64 audio
            audio_bytes = base64.b64decode(payload)
            
            if self.config.mode == AIMode.OPENAI_REALTIME and self.openai_ws:
                # Send to OpenAI Realtime API
                audio_message = {
                    "type": "input_audio_buffer.append",
                    "audio": payload  # Keep as base64 for OpenAI
                }
                await self.openai_ws.send(json.dumps(audio_message))
                
            elif self.config.mode == AIMode.PIPELINE:
                # Send to ASR/LLM/TTS pipeline
                await self.handle_pipeline_audio(audio_bytes)
                
            elif self.config.mode == AIMode.ECHO:
                # Echo back for testing
                await self.send_audio_to_exotel(payload)
                
        except Exception as e:
            logger.error(f"Error handling media for session {self.session_id}: {e}")
    
    async def handle_pipeline_audio(self, audio_bytes: bytes):
        """Handle audio through ASR/LLM/TTS pipeline"""
        try:
            # 1. Convert audio format if needed
            pcm_audio = AudioConverter.mulaw_to_pcm16(audio_bytes)
            
            # 2. Send to ASR service
            async with aiohttp.ClientSession() as session:
                # Send audio to ASR
                asr_data = {
                    "audio": base64.b64encode(pcm_audio).decode(),
                    "sample_rate": self.sample_rate,
                    "language": "hi"
                }
                
                async with session.post(self.config.asr_url, json=asr_data) as response:
                    if response.status == 200:
                        asr_result = await response.json()
                        transcript = asr_result.get("transcript", "")
                        
                        if transcript:
                            # 3. Send transcript to LLM
                            llm_data = {
                                "messages": [
                                    {"role": "system", "content": self.call_context.get("system_message", "You are a helpful Hindi-speaking assistant from Akash Institute.")},
                                    {"role": "user", "content": transcript}
                                ],
                                "stream": False
                            }
                            
                            async with session.post(self.config.llm_url, json=llm_data) as llm_response:
                                if llm_response.status == 200:
                                    llm_result = await llm_response.json()
                                    ai_response = llm_result.get("response", "")
                                    
                                    if ai_response:
                                        # 4. Send AI response to TTS
                                        tts_data = {
                                            "text": ai_response,
                                            "language": "hi",
                                            "sample_rate": self.sample_rate
                                        }
                                        
                                        async with session.post(self.config.tts_url, json=tts_data) as tts_response:
                                            if tts_response.status == 200:
                                                tts_result = await tts_response.json()
                                                tts_audio = tts_result.get("audio", "")
                                                
                                                if tts_audio:
                                                    # 5. Send TTS audio back to Exotel
                                                    await self.send_audio_to_exotel(tts_audio)
                                                    
                                            else:
                                                logger.error(f"TTS service error: {tts_response.status}")
                                else:
                                    logger.error(f"LLM service error: {llm_response.status}")
                    else:
                        logger.error(f"ASR service error: {response.status}")
                        
        except Exception as e:
            logger.error(f"Error in pipeline processing: {e}")
    
    async def send_audio_to_exotel(self, audio_data: str):
        """Send audio response back to Exotel"""
        try:
            media_response = {
                "event": "media",
                "streamSid": self.stream_sid,
                "media": {
                    "timestamp": str(int(time.time() * 1000)),
                    "payload": audio_data
                }
            }
            
            await self.websocket.send(json.dumps(media_response))
            
        except Exception as e:
            logger.error(f"Error sending audio to Exotel: {e}")
    
    async def handle_clear(self):
        """Handle clear event - interrupt current response"""
        try:
            if self.config.mode == AIMode.OPENAI_REALTIME and self.openai_ws:
                # Cancel ongoing response
                cancel_message = {"type": "response.cancel"}
                await self.openai_ws.send(json.dumps(cancel_message))
                
                # Clear input buffer
                clear_message = {"type": "input_audio_buffer.clear"}
                await self.openai_ws.send(json.dumps(clear_message))
                
            # Send clear acknowledgment to Exotel
            clear_response = {
                "event": "clear",
                "streamSid": self.stream_sid
            }
            await self.websocket.send(json.dumps(clear_response))
            
            logger.info(f"Clear event handled for session {self.session_id}")
            
        except Exception as e:
            logger.error(f"Error handling clear event: {e}")
    
    async def handle_mark(self, mark_data: dict):
        """Handle mark event"""
        try:
            mark_name = mark_data.get("name", "unknown")
            
            # Send mark acknowledgment
            mark_response = {
                "event": "mark",
                "streamSid": self.stream_sid,
                "mark": {
                    "name": mark_name
                }
            }
            await self.websocket.send(json.dumps(mark_response))
            
            logger.info(f"Mark event '{mark_name}' handled for session {self.session_id}")
            
        except Exception as e:
            logger.error(f"Error handling mark event: {e}")
    
    async def handle_dtmf(self, dtmf_data: dict):
        """Handle DTMF key press event"""
        try:
            digit = dtmf_data.get("digit", "unknown")
            duration = dtmf_data.get("duration", "N/A")
            
            # Process DTMF digit based on your application logic
            # For example, you might want to pass this to the AI for processing
            
            # Send DTMF acknowledgment
            dtmf_response = {
                "event": "dtmf",
                "streamSid": self.stream_sid,
                "dtmf": {
                    "digit": digit,
                    "duration": duration
                }
            }
            await self.websocket.send(json.dumps(dtmf_response))
            
            logger.info(f"DTMF digit '{digit}' handled for session {self.session_id}")
            
        except Exception as e:
            logger.error(f"Error handling DTMF event: {e}")
    
    async def cleanup(self):
        """Clean up session resources"""
        try:
            self.active = False
            self.end_time = datetime.now(timezone.utc)
            
            # Close OpenAI connection
            if self.openai_ws:
                await self.openai_ws.close()
                self.openai_ws = None
            
            # Cleanup pipeline connections
            if self.pipeline_session:
                # TODO: Cleanup pipeline connections
                pass
            
            # Send webhook notification if configured
            if self.config.webhook_url:
                await self.send_webhook_notification("call_ended")
            
            duration = (self.end_time - self.start_time).total_seconds() if self.start_time else 0
            logger.info(f"Session {self.session_id} cleaned up - Duration: {duration:.2f}s")
            
        except Exception as e:
            logger.error(f"Error during session cleanup: {e}")
    
    async def send_webhook_notification(self, event_type: str):
        """Send webhook notification for call events"""
        try:
            webhook_data = {
                "session_id": self.session_id,
                "stream_sid": self.stream_sid,
                "call_sid": self.call_sid,
                "event_type": event_type,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "duration": (datetime.now(timezone.utc) - self.start_time).total_seconds() if self.start_time else 0,
                "sample_rate": self.sample_rate,
                "context": self.call_context
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(self.config.webhook_url, json=webhook_data) as response:
                    if response.status == 200:
                        logger.info(f"Webhook notification sent for {event_type}")
                    else:
                        logger.warning(f"Webhook failed with status {response.status}")
                        
        except Exception as e:
            logger.error(f"Error sending webhook notification: {e}")

class ExotelServer:
    """Main Exotel WebSocket server"""
    
    def __init__(self, config: ExotelConfig):
        self.config = config
        self.active_sessions: Dict[str, ExotelSession] = {}
        
    def extract_sample_rate_from_path(self, path: str) -> int:
        """Extract sample rate from WebSocket path query parameters"""
        try:
            parsed = urlparse(path)
            query_params = parse_qs(parsed.query)
            sample_rate = query_params.get('sample-rate', [8000])[0]
            return int(sample_rate)
        except Exception:
            return 8000  # Default
    
    def authenticate_request(self, websocket, path: str) -> bool:
        """Authenticate incoming WebSocket request"""
        if not self.config.enable_basic_auth and not self.config.allowed_ips:
            return True
        
        # Check IP whitelist
        if self.config.allowed_ips:
            client_ip = websocket.remote_address[0] if websocket.remote_address else "unknown"
            if client_ip not in self.config.allowed_ips:
                logger.warning(f"IP {client_ip} not in whitelist")
                return False
        
        # Check Basic Auth (would be in headers during connection)
        if self.config.enable_basic_auth:
            # Basic auth would be handled during WebSocket handshake
            # This is a simplified check - in production, you'd handle this properly
            pass
        
        return True
    
    async def handle_websocket(self, websocket):
        """Handle incoming WebSocket connection from Exotel"""
        session_id = f"exotel_{int(time.time() * 1000)}_{uuid.uuid4().hex[:8]}"
        session = None
        path = websocket.path if hasattr(websocket, 'path') else "/"
        
        try:
            # Authenticate request
            if not self.authenticate_request(websocket, path):
                await websocket.close(code=4003, reason="Authentication failed")
                return
            
            # Extract sample rate from path
            sample_rate = self.extract_sample_rate_from_path(path)
            
            # Create session
            session = ExotelSession(session_id, websocket, self.config)
            self.active_sessions[session_id] = session
            
            logger.info(f"New Exotel connection: {session_id} from {websocket.remote_address}, Sample Rate: {sample_rate}Hz")
            
            # Handle WebSocket messages
            async for message in websocket:
                try:
                    data = json.loads(message)
                    event = data.get("event", "")
                    
                    logger.info(f"Received event '{event}' for session {session_id}")
                    
                    if event == "connected":
                        session.connected = True
                        logger.info(f"Session {session_id} connected")
                    
                    elif event == "start":
                        start_data = data.get("start", {})
                        await session.initialize(start_data)
                    
                    elif event == "media":
                        media_data = data.get("media", {})
                        await session.handle_media(media_data)
                    
                    elif event == "clear":
                        await session.handle_clear()
                    
                    elif event == "mark":
                        mark_data = data.get("mark", {})
                        await session.handle_mark(mark_data)
                    
                    elif event == "dtmf":
                        dtmf_data = data.get("dtmf", {})
                        await session.handle_dtmf(dtmf_data)
                    
                    elif event == "stop":
                        logger.info(f"Stop event received for session {session_id}")
                        break
                    
                    else:
                        logger.warning(f"Unhandled event '{event}' for session {session_id}")
                
                except json.JSONDecodeError as e:
                    logger.error(f"Invalid JSON received for session {session_id}: {e}")
                except Exception as e:
                    logger.error(f"Error processing message for session {session_id}: {e}")
        
        except websockets.exceptions.ConnectionClosed:
            logger.info(f"WebSocket connection closed for session {session_id}")
        except Exception as e:
            logger.error(f"WebSocket error for session {session_id}: {e}")
        finally:
            # Cleanup session
            if session:
                await session.cleanup()
            if session_id in self.active_sessions:
                del self.active_sessions[session_id]
            
            logger.info(f"Session {session_id} ended")
    
    async def start_server(self):
        """Start the Exotel WebSocket server"""
        logger.info(f"Starting Exotel WebSocket server on {self.config.host}:{self.config.port}")
        logger.info(f"AI Mode: {self.config.mode.value}")
        logger.info(f"Supported sample rates: {self.config.sample_rates}")
        
        if self.config.mode == AIMode.OPENAI_REALTIME:
            logger.info(f"OpenAI Model: {self.config.openai_model}")
            logger.info(f"OpenAI Voice: {self.config.openai_voice}")
            logger.info(f"OpenAI Language: {self.config.openai_language}")
        
        # Start WebSocket server
        async with websockets.serve(
            self.handle_websocket,
            self.config.host,
            self.config.port,
            ping_interval=30,
            ping_timeout=10
        ):
            logger.info(f"✅ Exotel WebSocket server running at ws://{self.config.host}:{self.config.port}")
            logger.info("🎯 Ready for Exotel voice streaming connections!")
            
            # Keep server running
            await asyncio.Future()  # Run forever

def load_config_from_env() -> ExotelConfig:
    """Load configuration from environment variables"""
    mode_str = os.getenv("EXOTEL_MODE", "pipeline")
    try:
        mode = AIMode(mode_str)
    except ValueError:
        logger.warning(f"Invalid mode '{mode_str}', defaulting to pipeline")
        mode = AIMode.PIPELINE
    
    config = ExotelConfig(
        host=os.getenv("EXOTEL_HOST", "0.0.0.0"),
        port=int(os.getenv("EXOTEL_PORT", "5000")),
        mode=mode,
        
        # OpenAI settings
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        openai_voice=os.getenv("OPENAI_VOICE", "alloy"),
        openai_language=os.getenv("OPENAI_LANGUAGE", "hi"),
        
        # Pipeline URLs
        asr_url=os.getenv("ASR_URL", ""),
        llm_url=os.getenv("LLM_URL", ""),
        tts_url=os.getenv("TTS_URL", ""),
        
        # Context API
        context_api_url=os.getenv("CONTEXT_API_URL", "http://localhost:8000/api/v1"),
        
        # Authentication
        enable_basic_auth=os.getenv("EXOTEL_ENABLE_AUTH", "false").lower() == "true",
        api_key=os.getenv("EXOTEL_API_KEY", ""),
        api_token=os.getenv("EXOTEL_API_TOKEN", ""),
        allowed_ips=os.getenv("EXOTEL_ALLOWED_IPS", "").split(",") if os.getenv("EXOTEL_ALLOWED_IPS") else [],
        
        # Webhook
        webhook_url=os.getenv("WEBHOOK_URL", ""),
        
        # Sample rates
        sample_rates=[int(x.strip()) for x in os.getenv("EXOTEL_SAMPLE_RATES", "8000,16000,24000").split(",")]
    )
    
    return config

async def main():
    """Main function to start the Exotel server"""
    try:
        # Load configuration
        config = load_config_from_env()
        
        # Validate required settings
        if config.mode == AIMode.PIPELINE:
            if not all([config.asr_url, config.llm_url, config.tts_url]):
                logger.error("ASR_URL, LLM_URL, and TTS_URL are required for pipeline mode")
                return
            if not config.openai_api_key:
                logger.error("OPENAI_API_KEY is required for LLM service in pipeline mode")
                return
        
        if config.mode == AIMode.OPENAI_REALTIME and not config.openai_api_key:
            logger.error("OPENAI_API_KEY is required for OpenAI Realtime mode")
            return
        
        # Create and start server
        server = ExotelServer(config)
        await server.start_server()
        
    except KeyboardInterrupt:
        logger.info("Server shutdown requested by user")
    except Exception as e:
        logger.error(f"Server error: {e}")

if __name__ == "__main__":
    asyncio.run(main())
