#!/usr/bin/env python3
"""
Docker Pipeline Mode Validation Test
====================================

Test script to validate that the Exotel server can connect to
the ASR/LLM/TTS pipeline services running in Docker containers.
This script runs inside the Docker network.
"""

import asyncio
import aiohttp
import sys
from urllib.parse import urlparse

async def test_service_connectivity(name: str, url: str):
    """Test if a service is accessible"""
    try:
        # Parse URL to get health endpoint
        parsed = urlparse(url)
        health_url = f"{parsed.scheme}://{parsed.netloc}/health"
        
        async with aiohttp.ClientSession() as session:
            async with session.get(health_url, timeout=10) as response:
                if response.status == 200:
                    print(f"✅ {name} service: Connected ({health_url})")
                    return True
                else:
                    print(f"❌ {name} service: HTTP {response.status} ({health_url})")
                    return False
    except Exception as e:
        print(f"❌ {name} service: Connection failed - {e}")
        return False

async def test_exotel_server():
    """Test Exotel WebSocket server"""
    try:
        # Test HTTP endpoint (if available)
        async with aiohttp.ClientSession() as session:
            async with session.get("http://localhost:5000", timeout=5):
                # WebSocket server might not have HTTP endpoint, so any response is good
                print("✅ Exotel WebSocket Server: Accessible")
                return True
    except Exception as e:
        # Try WebSocket connection
        try:
            import websockets
            async with websockets.connect("ws://localhost:5000", timeout=5):
                print("✅ Exotel WebSocket Server: WebSocket connection successful")
                return True
        except Exception:
            print(f"❌ Exotel WebSocket Server: Connection failed - {e}")
            return False

async def main():
    """Main test function"""
    print("🧪 Exotel Docker Pipeline Mode Validation Test")
    print("=" * 60)
    
    # Docker network URLs (these are the actual URLs the Exotel server uses)
    asr_url = "http://avr-asr-deepgram:6010/speech-to-text-stream"
    llm_url = "http://avr-llm-openai:6002/prompt-stream"
    tts_url = "http://avr-tts-deepgram:6011/text-to-speech-stream"
    
    print("Testing pipeline services (Docker network):")
    print(f"- ASR URL: {asr_url}")
    print(f"- LLM URL: {llm_url}")
    print(f"- TTS URL: {tts_url}")
    print("- Exotel Server: http://localhost:5000")
    print("-" * 60)
    
    # Test each service
    results = []
    results.append(await test_service_connectivity("ASR (Deepgram)", asr_url))
    results.append(await test_service_connectivity("LLM (OpenAI)", llm_url))
    results.append(await test_service_connectivity("TTS (Deepgram)", tts_url))
    results.append(await test_exotel_server())
    
    print("-" * 60)
    
    # Summary
    passed = sum(results)
    total = len(results)
    
    if passed == total:
        print(f"🎉 All tests passed! ({passed}/{total})")
        print("✅ Exotel pipeline mode is ready to use")
        print("")
        print("Next steps:")
        print("1. Configure Exotel dashboard with: ws://your-domain:5000")
        print("2. Test with: python3 exotel/test_client.py")
        sys.exit(0)
    else:
        print(f"❌ Some tests failed ({passed}/{total})")
        print("💡 Check Docker container logs:")
        print("   docker logs avr-asr-deepgram")
        print("   docker logs avr-llm-openai") 
        print("   docker logs avr-tts-deepgram")
        print("   docker logs avr-exotel-server")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
