import redis
import time

redis_client = redis.Redis(host='localhost' , port = 6379 , db = 0)
RATE_LIMIT_KEY = "email_rate_limit:" 
MAX_REQUESTS = 200 # PER MINUTE
WINDOW_SIZE = 60  # PER SECOND


def is_rate_limited() -> bool:
    """
    Sliding window rate limiter using Redis sorted set.
    Atomicity guaranteed via Redis pipeline (MULTI/EXEC).
    
    Uses Option B from assessment:
    Redis sorted set + ZREMRANGEBYSCORE
    
    Why sliding window over others:
    - Token bucket (DECR+TTL): doesn't handle bursts accurately
    - Fixed window (INCR+EXPIRE): allows 2x limit at window boundary
    - Sliding window: most accurate, no boundary spike issue
    
    Under Redis failure: fails OPEN — request is allowed through.
    This is intentional — dropping emails is worse than
    temporarily exceeding rate limit.
    """
    now = time.time()
    window_start = now - WINDOW_SIZE

    try:
        with redis_client.pipeline() as pipe:
            pipe.multi()  # BEGIN MULTI/EXEC block
            
            # Remove timestamps outside the window
            pipe.zremrangebyscore(RATE_LIMIT_KEY, '-inf', window_start)
            
            # Count remaining requests in window
            pipe.zcard(RATE_LIMIT_KEY)
            
            # Add current request timestamp
            pipe.zadd(RATE_LIMIT_KEY, {str(now): now})
            
            # Set expiry
            pipe.expire(RATE_LIMIT_KEY, WINDOW_SIZE)
            
            results = pipe.execute()  # EXEC

        current_count = results[1]  # zcard result

        if current_count >= MAX_REQUESTS:
            # Remove the entry we just added since we're rejecting
            redis_client.zrem(RATE_LIMIT_KEY, str(now))
            return True  # rate limited

        return False  # allowed

    except redis.RedisError:
        # Fail open — allow request if Redis is down
        return False
    