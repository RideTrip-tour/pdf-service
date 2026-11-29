import functools
import logging


log = logging.getLogger(__name__)


def safe_publish(func):
    """Safe call of event_publisher."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception:
            log.error(
                "Failed to publish %s", func.__name__, exc_info=True
            )
            return None
    return wrapper
