#!/usr/bin/env python3
"""
Exotel WebSocket Test Client
===========================

Test client that simulates Exotel's WebSocket voice streaming protocol
to test the AVR Exotel integration server.

Usage:
    python3 test_client.py ws://localhost:5000
    python3 test_client.py wss://your-domain.com --with-audio
"""

import asyncio
import websockets
import json
import base64
import sys
import argparse
from datetime import datetime
import uuid


# Sample audio data (silence) encoded in base64
SAMPLE_AUDIO_B64 = base64.b64encode(b'\x00' * 160).decode()  # 160 bytes of silence (20ms at 8kHz)

class ExotelTestClient:
    def __init__(self, server_url: str, with_audio: bool = False, student_id: str = None):
        self.server_url = server_url
        self.with_audio = with_audio
        self.student_id = student_id
        self.stream_sid = f"test_stream_{uuid.uuid4().hex[:8]}"
        self.call_sid = f"test_call_{uuid.uuid4().hex[:8]}"
        
    async def run_test(self):
        """Run the complete test sequence"""
        print("🧪 Exotel WebSocket Test Client")
        print("=" * 50)
        print(f"Server URL: {self.server_url}")
        print(f"Stream SID: {self.stream_sid}")
        print(f"Call SID: {self.call_sid}")
        if self.student_id:
            print(f"Student ID: {self.student_id}")
        print("=" * 50)
        
        try:
            async with websockets.connect(self.server_url) as websocket:
                print("✅ Connected to Exotel server!")
                
                # Run test sequence
                await self.send_connected_event(websocket)
                await asyncio.sleep(0.5)
                
                await self.send_start_event(websocket)
                await asyncio.sleep(0.5)
                
                if self.with_audio:
                    await self.send_media_events(websocket)
                    await asyncio.sleep(2)
                
                await self.send_dtmf_event(websocket)
                await asyncio.sleep(0.5)
                
                await self.send_mark_event(websocket)
                await asyncio.sleep(0.5)
                
                await self.send_clear_event(websocket)
                await asyncio.sleep(0.5)
                
                await self.send_stop_event(websocket)
                
                print("\n🎉 Test completed successfully!")
                
        except Exception as e:
            print(f"\n❌ Test failed: {e}")
            return False
        
        return True
    
    async def send_connected_event(self, websocket):
        """Send connected event"""
        event = {
            "event": "connected",
            "protocol": "Call",
            "version": "1.0.0"
        }
        
        await websocket.send(json.dumps(event))
        print("📤 Sent CONNECTED event")
    
    async def send_start_event(self, websocket):
        """Send start event with call details"""
        custom_params = {}
        if self.student_id:
            custom_params["student_id"] = self.student_id
        
        event = {
            "event": "start",
            "sequence_number": 1,
            "stream_sid": self.stream_sid,
            "start": {
                "stream_sid": self.stream_sid,
                "call_sid": self.call_sid,
                "account_sid": "test_account_12345",
                "from": "+1234567890",
                "to": "+0987654321",
                "custom_parameters": custom_params,
                "media_format": {
                    "encoding": "mulaw",
                    "sample_rate": 8000,
                    "channels": 1
                }
            }
        }
        
        await websocket.send(json.dumps(event))
        print("📤 Sent START event")
        
        if custom_params:
            print(f"   📋 Custom parameters: {custom_params}")
    
    async def send_media_events(self, websocket):
        """Send multiple media events with audio data"""
        print("📤 Sending MEDIA events...")
        
        for i in range(5):  # Send 5 audio packets
            event = {
                "event": "media",
                "sequence_number": i + 2,
                "stream_sid": self.stream_sid,
                "media": {
                    "chunk": i + 1,
                    "timestamp": str(int(datetime.now().timestamp() * 1000)),
                    "payload": SAMPLE_AUDIO_B64
                }
            }
            
            await websocket.send(json.dumps(event))
            print(f"   📦 Sent media chunk {i + 1}")
            
            # Listen for potential echo responses
            try:
                response = await asyncio.wait_for(websocket.recv(), timeout=1.0)
                response_data = json.loads(response)
                if response_data.get("event") == "media":
                    print(f"   📨 Received media response for chunk {i + 1}")
            except asyncio.TimeoutError:
                pass
            except Exception as e:
                print(f"   ⚠️  Error receiving response: {e}")
            
            await asyncio.sleep(0.2)  # 200ms between audio packets
    
    async def send_dtmf_event(self, websocket):
        """Send DTMF key press event"""
        event = {
            "event": "dtmf",
            "sequence_number": 7,
            "stream_sid": self.stream_sid,
            "dtmf": {
                "digit": "1",
                "duration": "100"
            }
        }
        
        await websocket.send(json.dumps(event))
        print("📤 Sent DTMF event (digit: 1)")
        
        # Wait for acknowledgment
        try:
            response = await asyncio.wait_for(websocket.recv(), timeout=2.0)
            response_data = json.loads(response)
            if response_data.get("event") == "dtmf":
                print("   ✅ Received DTMF acknowledgment")
        except asyncio.TimeoutError:
            print("   ⚠️  No DTMF acknowledgment received")
    
    async def send_mark_event(self, websocket):
        """Send mark event"""
        event = {
            "event": "mark",
            "sequence_number": 8,
            "stream_sid": self.stream_sid,
            "mark": {
                "name": "test_boundary"
            }
        }
        
        await websocket.send(json.dumps(event))
        print("📤 Sent MARK event (name: test_boundary)")
        
        # Wait for acknowledgment
        try:
            response = await asyncio.wait_for(websocket.recv(), timeout=2.0)
            response_data = json.loads(response)
            if response_data.get("event") == "mark":
                print("   ✅ Received MARK acknowledgment")
        except asyncio.TimeoutError:
            print("   ⚠️  No MARK acknowledgment received")
    
    async def send_clear_event(self, websocket):
        """Send clear event to interrupt"""
        event = {
            "event": "clear",
            "sequence_number": 9,
            "stream_sid": self.stream_sid
        }
        
        await websocket.send(json.dumps(event))
        print("📤 Sent CLEAR event")
        
        # Wait for acknowledgment
        try:
            response = await asyncio.wait_for(websocket.recv(), timeout=2.0)
            response_data = json.loads(response)
            if response_data.get("event") == "clear":
                print("   ✅ Received CLEAR acknowledgment")
        except asyncio.TimeoutError:
            print("   ⚠️  No CLEAR acknowledgment received")
    
    async def send_stop_event(self, websocket):
        """Send stop event to end the call"""
        event = {
            "event": "stop",
            "sequence_number": 10,
            "stream_sid": self.stream_sid,
            "stop": {
                "call_sid": self.call_sid,
                "account_sid": "test_account_12345",
                "reason": "test_completed"
            }
        }
        
        await websocket.send(json.dumps(event))
        print("📤 Sent STOP event")

async def main():
    parser = argparse.ArgumentParser(description="Test Exotel WebSocket server")
    parser.add_argument("url", help="WebSocket server URL (e.g., ws://localhost:5000)")
    parser.add_argument("--with-audio", action="store_true", help="Send audio data during test")
    parser.add_argument("--student-id", help="Student ID for context testing")
    parser.add_argument("--sample-rate", type=int, choices=[8000, 16000, 24000], default=8000,
                        help="Sample rate to test (default: 8000)")
    
    args = parser.parse_args()
    
    # Add sample rate parameter to URL if specified
    url = args.url
    if args.sample_rate != 8000:
        separator = "&" if "?" in url else "?"
        url = f"{url}{separator}sample-rate={args.sample_rate}"
    
    client = ExotelTestClient(url, args.with_audio, args.student_id)
    
    try:
        success = await client.run_test()
        if success:
            print("\n✅ All tests passed!")
            sys.exit(0)
        else:
            print("\n❌ Some tests failed!")
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n👋 Test interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n💥 Unexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
