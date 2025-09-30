#!/usr/bin/env python3
"""
Pipeline Mode Validation Test
============================

Test script to validate that the Exotel server can connect to
the ASR/LLM/TTS pipeline services.
"""

import asyncio
import aiohttp
import sys
import os
from urllib.parse import urlparse

async def test_service_connectivity(name: str, url: str):
    """Test if a service is accessible"""
    try:
        # Parse URL to get health endpoint
        parsed = urlparse(url)
        health_url = f"{parsed.scheme}://{parsed.netloc}/health"
        
        async with aiohttp.ClientSession() as session:
            async with session.get(health_url, timeout=5) as response:
                if response.status == 200:
                    print(f"✅ {name} service: Connected ({health_url})")
                    return True
                else:
                    print(f"❌ {name} service: HTTP {response.status} ({health_url})")
                    return False
    except Exception as e:
        print(f"❌ {name} service: Connection failed - {e}")
        return False

async def test_akash_context_api(context_url: str):
    """Test Akash context API"""
    try:
        test_url = f"{context_url}/context/openai-system-instructions?student_id=test"
        
        async with aiohttp.ClientSession() as session:
            async with session.get(test_url, timeout=5) as response:
                if response.status == 200:
                    data = await response.json()
                    print("✅ Akash Context API: Connected")
                    print(f"   Sample response: {data.get('system_message', 'No message')[:50]}...")
                    return True
                else:
                    print(f"❌ Akash Context API: HTTP {response.status}")
                    return False
    except Exception as e:
        print(f"❌ Akash Context API: Connection failed - {e}")
        return False

async def main():
    """Main test function"""
    print("🧪 Exotel Pipeline Mode Validation Test")
    print("=" * 50)
    
    # Load environment variables (simulate .env loading)
    asr_url = os.getenv("ASR_URL", "http://localhost:6010/speech-to-text-stream")
    llm_url = os.getenv("LLM_URL", "http://localhost:6002/prompt-stream")
    tts_url = os.getenv("TTS_URL", "http://localhost:6011/text-to-speech-stream")
    context_url = os.getenv("CONTEXT_API_URL", "http://localhost:8000/api/v1")
    
    print("Testing pipeline services:")
    print(f"- ASR URL: {asr_url}")
    print(f"- LLM URL: {llm_url}")
    print(f"- TTS URL: {tts_url}")
    print(f"- Context URL: {context_url}")
    print("-" * 50)
    
    # Test each service
    results = []
    results.append(await test_service_connectivity("ASR (Deepgram)", asr_url))
    results.append(await test_service_connectivity("LLM (OpenAI)", llm_url))
    results.append(await test_service_connectivity("TTS (Deepgram)", tts_url))
    results.append(await test_akash_context_api(context_url))
    
    print("-" * 50)
    
    # Summary
    passed = sum(results)
    total = len(results)
    
    if passed == total:
        print(f"🎉 All tests passed! ({passed}/{total})")
        print("✅ Exotel pipeline mode is ready to use")
        sys.exit(0)
    else:
        print(f"❌ Some tests failed ({passed}/{total})")
        print("💡 Make sure all services are running:")
        print("   docker-compose -f docker-compose-exotel.yml up")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
