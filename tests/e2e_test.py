#!/usr/bin/env python3
"""
End-to-end test for InsightQueue system

Usage: python tests/e2e_test.py

Prerequisites: Docker Compose services running
"""

import asyncio
import httpx
import time
import sys


async def main():
    base_url = "http://localhost:8000"

    print("=" * 60)
    print("InsightQueue End-to-End Test")
    print("=" * 60)

    # 1. Health check
    print("\n1. Checking API health...")
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{base_url}/health")
            assert response.status_code == 200, f"Expected 200, got {response.status_code}"
            print("   ✓ API is healthy")
    except Exception as e:
        print(f"   ✗ Health check failed: {e}")
        return False

    # 2. Submit job
    print("\n2. Submitting test job...")
    job_data = {"type": "summarize", "data": {"text": "Test document for summarization."}}
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(f"{base_url}/tasks/", json=job_data)
            assert response.status_code == 201, f"Expected 201, got {response.status_code}"
            job_id = response.json()["job_id"]
            print(f"   ✓ Job submitted: {job_id}")
    except Exception as e:
        print(f"   ✗ Job submission failed: {e}")
        return False

    # 3. Poll for completion
    print("\n3. Waiting for job completion...")
    max_wait = 30
    start_time = time.time()
    job_status = None

    while time.time() - start_time < max_wait:
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{base_url}/tasks/{job_id}")
                job_status = response.json()

                if job_status["status"] == "COMPLETED":
                    elapsed = time.time() - start_time
                    print(f"   ✓ Job completed in {elapsed:.2f}s")
                    print(f"   Result: {job_status['result']}")
                    break
                elif job_status["status"] == "FAILED":
                    print(f"   ✗ Job failed: {job_status}")
                    return False

                # Show progress
                print(f"   ... Job status: {job_status['status']} (waiting {int(time.time() - start_time)}s)")
                await asyncio.sleep(1)
        except Exception as e:
            print(f"   ✗ Error checking job status: {e}")
            return False
    else:
        print(f"   ✗ Job did not complete within {max_wait}s")
        print(f"   Last status: {job_status}")
        return False

    # 4. Test cache hit
    print("\n4. Testing cache hit...")
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(f"{base_url}/tasks/", json=job_data)
            result = response.json()
            if result.get("cached"):
                print("   ✓ Cache hit successful")
                print(f"   Cached result: {result.get('result')}")
            else:
                print("   ✗ Expected cache hit, got new job")
                print(f"   Response: {result}")
                return False
    except Exception as e:
        print(f"   ✗ Cache test failed: {e}")
        return False

    # 5. Check metrics
    print("\n5. Checking metrics...")
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{base_url}/metrics/")
            metrics = response.json()
            print(f"   Queue depth: {metrics['queue_depth']}")
            print(f"   Active workers: {metrics['active_workers']}")
            print(f"   Total jobs: {metrics['total_jobs']}")
            print(f"   Completed jobs: {metrics['completed_jobs']}")

            if metrics['active_workers'] == 0:
                print("   ⚠ Warning: No active workers detected")
            else:
                print(f"   ✓ {metrics['active_workers']} active worker(s) detected")

            print("   ✓ Metrics retrieved successfully")
    except Exception as e:
        print(f"   ✗ Metrics check failed: {e}")
        return False

    print("\n" + "=" * 60)
    print("✓ All E2E tests passed!")
    print("=" * 60)
    return True


if __name__ == "__main__":
    try:
        success = asyncio.run(main())
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nTest failed with exception: {e}")
        sys.exit(1)
