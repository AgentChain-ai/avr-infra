#!/usr/bin/env python3
"""
Local SIP Call Test
==================

Test script that simulates a real phone call by connecting directly
to the Asterisk server and routing through the Exotel WebSocket.
"""

import asyncio
import websockets
import json
import base64
import sys
from datetime import datetime
import uuid

class CallSimulator:
    def __init__(self, exotel_url: str, phone_number: str = "+919876543210"):
        self.exotel_url = exotel_url
        self.phone_number = phone_number
        self.call_sid = f"call_{uuid.uuid4().hex[:12]}"
        self.stream_sid = f"stream_{uuid.uuid4().hex[:12]}"
        
    async def simulate_call(self, student_id: str = "test123", duration: int = 30):
        """Simulate a complete phone call"""
        print(f"📞 Simulating call from {self.phone_number}")
        print(f"🎓 Student ID: {student_id}")
        print(f"⏱️  Duration: {duration} seconds")
        print("=" * 50)
        
        try:
            async with websockets.connect(self.exotel_url) as websocket:
                # Step 1: Connected event
                await self.send_connected(websocket)
                await asyncio.sleep(1)
                
                # Step 2: Start event
                await self.send_start(websocket, student_id)
                await asyncio.sleep(2)
                
                # Step 3: Simulate conversation
                await self.simulate_conversation(websocket, duration)
                
                # Step 4: End call
                await self.send_stop(websocket)
                
                print("✅ Call simulation completed!")
                
        except Exception as e:
            print(f"❌ Call simulation failed: {e}")
    
    async def send_connected(self, websocket):
        """Send connected event"""
        event = {
            "event": "connected",
            "protocol": "exotel-stream",
            "version": "1.0.0"
        }
        await websocket.send(json.dumps(event))
        print("📡 Connected to Exotel server")
    
    async def send_start(self, websocket, student_id):
        """Send start event with call details"""
        event = {
            "event": "start",
            "stream_sid": self.stream_sid,
            "call_sid": self.call_sid,
            "account_sid": "test_account",
            "media_format": {
                "sample_rate": "8000",
                "encoding": "mulaw",
                "channels": "1"
            },
            "custom_parameters": {
                "student_id": student_id,
                "caller_number": self.phone_number,
                "called_number": "+911234567890"
            }
        }
        await websocket.send(json.dumps(event))
        print(f"🚀 Started call session: {self.call_sid}")
    
    async def simulate_conversation(self, websocket, duration):
        """Simulate a conversation with audio chunks"""
        print("🎤 Starting conversation simulation...")
        
        # Simulate greeting
        await self.send_audio_chunk(websocket, "Hello, this is a test greeting")
        await asyncio.sleep(3)
        
        # Simulate user speaking
        for i in range(duration // 5):
            await self.send_audio_chunk(websocket, f"User speech chunk {i+1}")
            await asyncio.sleep(2)
            
            # Listen for AI response
            try:
                response = await asyncio.wait_for(websocket.recv(), timeout=3.0)
                data = json.loads(response)
                if data.get("event") == "media":
                    print("🤖 Received AI response chunk")
            except asyncio.TimeoutError:
                pass
            except json.JSONDecodeError:
                pass
            
            await asyncio.sleep(3)
    
    async def send_audio_chunk(self, websocket, description):
        """Send simulated audio chunk"""
        # Generate silence as placeholder audio
        audio_data = b'\x80' * 160  # mu-law silence for 20ms at 8kHz
        audio_b64 = base64.b64encode(audio_data).decode()
        
        event = {
            "event": "media",
            "stream_sid": self.stream_sid,
            "media": {
                "timestamp": str(int(datetime.now().timestamp() * 1000)),
                "payload": audio_b64
            }
        }
        
        await websocket.send(json.dumps(event))
        print(f"🎵 Sent audio: {description}")
    
    async def send_stop(self, websocket):
        """Send stop event"""
        event = {
            "event": "stop",
            "stream_sid": self.stream_sid
        }
        await websocket.send(json.dumps(event))
        print("🛑 Call ended")

async def main():
    if len(sys.argv) < 2:
        print("Usage: python3 call_simulator.py <websocket_url> [student_id] [duration]")
        print("Example: python3 call_simulator.py ws://localhost:5000 test123 60")
        sys.exit(1)
    
    url = sys.argv[1]
    student_id = sys.argv[2] if len(sys.argv) > 2 else "test123"
    duration = int(sys.argv[3]) if len(sys.argv) > 3 else 30
    
    simulator = CallSimulator(url)
    await simulator.simulate_call(student_id, duration)

if __name__ == "__main__":
    asyncio.run(main())
