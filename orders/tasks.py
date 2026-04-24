import logging
from celery import shared_task
from celery.exceptions import Reject
from django.utils import timezone
from .rate_limiter import is_rate_limited

logger = logging.getLogger(__name__)

MAX_RETRIES = 3

@shared_task(
    bind=True,
    max_retries=MAX_RETRIES,
    acks_late=True,                    # ack only after task completes
    reject_on_worker_lost=True,        # requeue if worker dies
    default_retry_delay=5,
)
def send_email_task(self, email: str, subject: str, body: str):
    """
    Send transactional email with:
    - Rate limiting (200/min via Redis sliding window)
    - Exponential backoff retry
    - Dead letter handling after max retries
    """
    try:
        # Check rate limit before processing
        if is_rate_limited():
            logger.warning(f'Rate limited — requeueing email to {email}')
            # Retry with exponential backoff
            raise self.retry(
                countdown=2 ** self.request.retries,
                exc=Exception('Rate limit exceeded')
            )

        # Simulate email sending
        # Replace with actual email provider SDK call
        logger.info(f'Sending email to {email}: {subject}')
        
        # Simulate occasional failures for testing
        if email.startswith('fail_'):
            raise Exception(f'Simulated failure for {email}')

        logger.info(f'Email sent successfully to {email}')
        return {'status': 'sent', 'email': email}

    except self.MaxRetriesExceededError:
        # Dead letter — log permanently failed job
        handle_dead_letter(email, subject, body)
        raise Reject('Max retries exceeded', requeue=False)

    except Exception as exc:
        if self.request.retries < MAX_RETRIES:
            logger.warning(
                f'Retry {self.request.retries + 1}/{MAX_RETRIES} '
                f'for {email}. Error: {exc}'
            )
            raise self.retry(
                exc=exc,
                countdown=2 ** self.request.retries  # 1, 2, 4 seconds
            )
        else:
            handle_dead_letter(email, subject, body)
            raise Reject('Max retries exceeded', requeue=False)


def handle_dead_letter(email: str, subject: str, body: str):
    """
    Handle permanently failed jobs.
    In production: save to DB, alert on-call, push to dead letter queue.
    """
    logger.error(
        f'DEAD LETTER — Email permanently failed: '
        f'to={email}, subject={subject}'
    )
    # Save to database for manual review
    from .models import FailedEmail
    FailedEmail.objects.create(
        email=email,
        subject=subject,
        body=body,
        failed_at=timezone.now()
    )