# System Architecture Design

## Architecture Choice: Celery + Redis

### Options Evaluated

1. **Custom Implementation (threading/multiprocessing)**
   - **Trade-offs**: Extremely lightweight with no external dependencies. However, it lacks persistence, robust retry mechanisms, and cross-process orchestration. It is very susceptible to data loss if the server crashes.
   - **Conclusion**: Unsuitable for transactional emails where reliability and resilience against crashes are critical requirements.

2. **Django Q**
   - **Trade-offs**: Integrates natively with the Django ORM, requiring no external broker if using the database backend. It is easy to set up. However, database polling under burst loads (e.g., 2,000 requests in 10 seconds) creates severe database contention and performance bottlenecks.
   - **Conclusion**: Good for light workloads but scales poorly under sudden spikes.

3. **Celery + Redis (Chosen Solution)**
   - **Trade-offs**: Introduces operational complexity by requiring an external Redis broker and dedicated worker processes. However, it excels in high-throughput environments. Redis handles thousands of pub/sub and list operations per second efficiently without locking up the primary database.
   - **Why I chose it**: Celery natively supports critical features like `acks_late` and exponential backoff. Redis is exceptionally fast and can double as both a message broker and a centralized atomic state store for the rate limiter. This architecture effortlessly handles burst traffic and guarantees robust failure recovery.

---

## Rate Limiter Design

For the rate limiter, I implemented **Option B: Sliding Window using Redis Sorted Sets**.

### 1. Why Sliding Window over alternatives?
- **Token Bucket (DECR + TTL)**: While simple, token buckets can be imprecise during bursts and don't cleanly represent a rolling boundary.
- **Fixed Window (INCR + EXPIRE)**: This approach suffers from boundary conditions. If 200 emails are sent at 11:59:59 and another 200 at 12:00:01, it effectively allows 400 requests within a 2-second period, severely violating the 200 emails/minute limit.
- **Sliding Window (Chosen)**: By storing timestamps in a sorted set (`ZADD`), we can precisely drop outdated requests (`ZREMRANGEBYSCORE`) and count only the valid ones (`ZCARD`) within the exact trailing 60-second window. It enforces a strict, smooth rate limit regardless of when spikes occur.

### 2. Guaranteeing Atomicity
I guaranteed atomicity using a **Redis Pipeline (`MULTI/EXEC`) block**. When the rate limiter checks the threshold, it sends a block of commands (`ZREMRANGEBYSCORE`, `ZCARD`, `ZADD`, `EXPIRE`) that Redis executes transactionally. This ensures that even under concurrent burst loads (e.g., thousands of incoming tasks in seconds), no race conditions can occur. The count is consistently accurate across all worker threads.

### 3. Redis Failure Handling (Fail Open vs. Closed)
If Redis becomes unavailable (e.g., connection timeouts, crashed node), the implementation catches the `redis.RedisError` and explicitly **fails open** (it allows the email to be processed). 

**Why?** In the context of transactional emails (order confirmations, OTPs), availability is generally more important than strict rate compliance. Failing open means we risk briefly angering the third-party email provider, but failing closed means core business flows (like a user unable to log in because they didn't receive an OTP) are completely blocked.
