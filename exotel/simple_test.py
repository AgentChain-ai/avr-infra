#!/usr/bin/env python3
"""
Simple WebSocket Test
====================
Quick test to verify the Exotel WebSocket server is accessible.
"""

import asyncio
import websockets
import json

async def test_websocket():
    try:
        print("🔌 Connecting to Exotel WebSocket server...")
        
        async with websockets.connect("ws://localhost:5000") as websocket:
            print("✅ WebSocket connection established!")
            
            # Send a connected event
            connected_event = {
                "event": "connected",
                "protocol": "exotel-stream",
                "version": "1.0.0"
            }
            
            await websocket.send(json.dumps(connected_event))
            print("📤 Sent connected event")
            
            # Wait for a response or timeout
            try:
                response = await asyncio.wait_for(websocket.recv(), timeout=5.0)
                print(f"📥 Received: {response}")
                
                # Send a start event
                start_event = {
                    "event": "start",
                    "stream_sid": "test_stream_123",
                    "call_sid": "test_call_456",
                    "account_sid": "test_account_789",
                    "media_format": {
                        "sample_rate": "8000",
                        "encoding": "mulaw",
                        "channels": "1"
                    },
                    "custom_parameters": {
                        "student_id": "test123"
                    }
                }
                
                await websocket.send(json.dumps(start_event))
                print("📤 Sent start event")
                
                # Wait for acknowledgment
                try:
                    response = await asyncio.wait_for(websocket.recv(), timeout=5.0)
                    print(f"📥 Received: {response}")
                except asyncio.TimeoutError:
                    print("⏰ No immediate response (normal for WebSocket server)")
                
                print("🎉 WebSocket test completed successfully!")
                
            except asyncio.TimeoutError:
                print("⏰ No response received within timeout (may be normal)")
                print("✅ Connection is working!")
            
    except Exception as e:
        print(f"❌ WebSocket test failed: {e}")
        return False
    
    return True

async def main():
    print("🧪 Simple WebSocket Connection Test")
    print("=" * 40)
    
    success = await test_websocket()
    
    if success:
        print("\n🎯 Exotel WebSocket server is ready!")
        print("Next steps:")
        print("1. Configure Exotel dashboard with: ws://your-domain:5000")  
        print("2. Start making calls to test the full pipeline")
    else:
        print("\n❌ WebSocket server test failed")
        print("Check container logs: docker logs avr-exotel-server")

if __name__ == "__main__":
    asyncio.run(main())
