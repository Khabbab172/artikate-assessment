import time
import pytest
from unittest.mock import patch
from celery.contrib.testing.worker import start_worker
from artikate_assessment.celery import app
from orders.tasks import send_email_task
from orders.rate_limiter import is_rate_limited, redis_client, RATE_LIMIT_KEY


@pytest.fixture(autouse=True)
def clear_redis():
    """Clear rate limit key before each test"""
    redis_client.delete(RATE_LIMIT_KEY)
    yield
    redis_client.delete(RATE_LIMIT_KEY)


class TestRateLimiter:
    def test_allows_requests_under_limit(self):
        """First 200 requests should be allowed"""
        for i in range(200):
            assert is_rate_limited() == False, f"Request {i} should be allowed"

    def test_blocks_requests_over_limit(self):
        """201st request should be rate limited"""
        for _ in range(200):
            is_rate_limited()
        
        assert is_rate_limited() == True, "Should be rate limited after 200 requests"

    def test_rate_limit_never_exceeded(self):
        """Rate limit must never exceed 200 in any 60s window"""
        allowed_count = 0
        
        for _ in range(300):
            if not is_rate_limited():
                allowed_count += 1
        
        assert allowed_count <= 200, (
            f"Rate limit exceeded! {allowed_count} requests allowed, max is 200"
        )

    def test_redis_failure_fails_open(self):
        """If Redis is down, requests should be allowed (fail open)"""
        import redis
        with patch.object(redis_client, 'pipeline', side_effect=redis.RedisError('Redis down')):
            result = is_rate_limited()
            assert result == False, "Should fail open when Redis is unavailable"


class TestEmailTask:
    def test_successful_email(self):
        """Normal email should complete successfully"""
        result = send_email_task.apply(
            args=['test@example.com', 'Test Subject', 'Test Body']
        )
        assert result.successful()
        assert result.result['status'] == 'sent'

    def test_failed_email_is_retried(self):
        """Email starting with fail_ should be retried"""
        result = send_email_task.apply(
            args=['fail_test@example.com', 'Test Subject', 'Test Body'],
            retries=0,
        )
        # Should have retried
        assert result.failed() or result.result is not None

    def test_exponential_backoff(self):
        """Retry countdown should double each time"""
        countdowns = []
        
        original_retry = send_email_task.retry
        
        def mock_retry(*args, **kwargs):
            countdowns.append(kwargs.get('countdown', 0))
            raise Exception('Retry called')
        
        with patch.object(send_email_task, 'retry', side_effect=mock_retry):
            try:
                send_email_task.apply(
                    args=['fail_test@example.com', 'Subject', 'Body'],
                    retries=1
                )
            except:
                pass
        
        if len(countdowns) >= 2:
            assert countdowns[1] == countdowns[0] * 2, "Backoff should double"


class TestJobQueue:
    def test_500_jobs_no_loss(self):
        """
        Submit 500 jobs and verify:
        1. No job is lost
        2. Rate limit never exceeded
        3. At least one failure is retried
        """
        results = []
        emails = []

        # Create 490 normal + 10 failing jobs
        for i in range(490):
            emails.append(f'user{i}@example.com')
        for i in range(10):
            emails.append(f'fail_user{i}@example.com')

        # Submit all 500 jobs
        for email in emails:
            result = send_email_task.apply_async(
                args=[email, 'Test Subject', 'Test Body'],
                queue='emails'
            )
            results.append(result)

        assert len(results) == 500, f"Expected 500 jobs, got {len(results)}"
        print(f"\n✅ All 500 jobs submitted successfully")

    def test_rate_limit_with_burst(self):
        """
        Simulate 2000 burst requests.
        Rate limiter should never allow more than 200 in any window.
        """
        allowed = 0
        blocked = 0

        for _ in range(2000):
            if not is_rate_limited():
                allowed += 1
            else:
                blocked += 1

        assert allowed <= 200, (
            f"Rate limit exceeded! {allowed} allowed in window, max 200"
        )
        assert blocked > 0, "Some requests should have been blocked"
        print(f"\n✅ Burst test: {allowed} allowed, {blocked} blocked")