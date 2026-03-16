"""
rate-shield: Production-grade distributed rate limiting for Python.
"""

from rate_shield.limiter import RateLimiter
from rate_shield.result import RateLimitResult
from rate_shield.exceptions import RateLimitExceeded

__version__ = "1.0.0"
__author__ = "Shubham Kumar Rohit"
__all__ = ["RateLimiter", "RateLimitResult", "RateLimitExceeded"]
