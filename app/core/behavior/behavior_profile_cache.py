"""
app/core/behavior/behavior_profile_cache.py

Phase 18 — Behavioral Intelligence

In-memory TTL cache for UserBehaviorProfile.
Thread-safe via RLock.
No background cleanup thread — lazy expiry on get().
Phase 19 debt: add max size cap + eviction on set().
"""

import logging
import time
from threading import RLock

from app.core.behavior.behavior_types import UserBehaviorProfile

logger = logging.getLogger("behavior_profile_cache")


class BehaviorProfileCache:
    """
    In-memory TTL cache keyed by user_id.
    One cache instance shared across all identities — user_id is the key.
    Thread-safe — uses RLock for all read/write operations.
    Lazy expiry — expired entries removed on get(), not on set().

    Phase 19 debt:
        - Add max size cap
        - Evict expired entries on set()
    """

    def __init__(self, ttl_seconds: int = 300) -> None:
        """
        Args:
            ttl_seconds: Cache TTL in seconds. Default 300 (5 minutes).
        """
        self._ttl = ttl_seconds if isinstance(ttl_seconds, int) and ttl_seconds > 0 else 300
        self._cache:  dict[str, tuple[UserBehaviorProfile, float]] = {}
        self._lock    = RLock()

        logger.info(
            "behavior_profile_cache: initialized with TTL=%ds", ttl_seconds
        )

    def get(self, user_id: str) -> UserBehaviorProfile | None:
        """
        Return cached profile if exists and not expired.
        Remove entry if expired (lazy eviction).
        Returns None if not found or expired.
        Never raises.
        """
        try:
            if not isinstance(user_id, str) or not user_id:
               return None
            with self._lock:
                entry = self._cache.get(user_id)
                if entry is None:
                    return None

                profile, expires_at = entry

                if time.monotonic() > expires_at:
                    del self._cache[user_id]
                    logger.debug(
                        "behavior_profile_cache: expired entry evicted "
                        "for user_id=%s", user_id
                    )
                    return None

                return profile

        except Exception as e:
            logger.warning(
                "behavior_profile_cache: get failed for user_id=%s: %s",
                user_id, str(e)
            )
            return None

    def set(self, user_id: str, profile: UserBehaviorProfile) -> None:
        """
        Store profile with TTL expiry timestamp.
        Overwrites existing entry if present.
        Never raises.
        """
        try:
            if not isinstance(user_id, str) or not user_id:
                logger.warning(
                    "behavior_profile_cache: set called with invalid "
                    "user_id=%r", user_id
                )
                return

            if not isinstance(profile, UserBehaviorProfile):
                logger.warning(
                    "behavior_profile_cache: set called with invalid "
                    "profile type=%r", type(profile)
                )
                return

            expires_at = time.monotonic() + self._ttl

            with self._lock:
                self._cache[user_id] = (profile, expires_at)

            logger.debug(
                "behavior_profile_cache: cached profile for user_id=%s "
                "expires_in=%ds", user_id, self._ttl
            )

        except Exception as e:
            logger.warning(
                "behavior_profile_cache: set failed for user_id=%s: %s",
                user_id, str(e)
            )

    def invalidate(self, user_id: str) -> None:
        """
        Remove cached profile for user_id.
        Called by MemoryWriter after saving new behavior.
        No-op if user_id not in cache.
        Never raises.
        """
        try:
            with self._lock:
                removed = self._cache.pop(user_id, None)

            if removed is not None:
                logger.debug(
                    "behavior_profile_cache: invalidated cache "
                    "for user_id=%s", user_id
                )

        except Exception as e:
            logger.warning(
                "behavior_profile_cache: invalidate failed for "
                "user_id=%s: %s", user_id, str(e)
            )

    def invalidate_by_identity(self, identity) -> None:
        """
        Extract user_id from identity and invalidate cache entry.
        Called by BehaviorService.invalidate().
        Never raises.
        """
        try:
            user_id = getattr(identity, "user_id", None)
            if isinstance(user_id, str) and user_id:
                self.invalidate(user_id)
        except Exception as e:
            logger.warning(
                "behavior_profile_cache: invalidate_by_identity failed: %s",
                str(e)
            )        

    def clear_all(self) -> None:
        """
        Clear entire cache.
        Used for testing or emergency reset.
        Never raises.
        """
        try:
            with self._lock:
                count = len(self._cache)
                self._cache.clear()

            logger.info(
                "behavior_profile_cache: cleared %d entries", count
            )

        except Exception as e:
            logger.warning(
                "behavior_profile_cache: clear_all failed: %s", str(e)
            )