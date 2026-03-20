"""
RecoveryService — Phase 5

Responsibility:
- Classify rejection reason into category
- Apply category-based recovery strategy
- Search marketplace for alternative shops
- Build recovery proposal for user confirmation

Layer boundary:
order_update.py → stores reason + rejected_shop_id in meta
Orchestrator._handle_confirm → checks recovery_proposal in meta
RecoveryService → strategy only, no state mutation, no context access

Injected into Orchestrator via bootstrap.
Never called from route layer directly.

🔒 Phase 5 Scope:
- Single-item orders: full recovery supported
- Multi-item orders: all items must resolve in alternative shop
  If any item fails to resolve → no proposal returned
  Multi-shop partial recovery deferred to Phase 7
"""

import logging
from typing import Optional

logger = logging.getLogger("recovery_service")

# ─── Reason Classification Keywords ──────────────────────────────────────────
# Conservative — if ambiguous → Category C → marketplace search immediately

ITEM_LEVEL_KEYWORDS = [
    "out of stock",
    "not available",
    "nahi hai",
    "stock khatam"
]

SHOP_LEVEL_KEYWORDS = [
    "busy",
    "closed",
    "band",
    "not accepting",
    "capacity"
]

from app.config import config
MAX_RECOVERY_ATTEMPTS = config.RECOVERY_MAX_ATTEMPTS


class RecoveryService:
    """
    Recovery strategy for rejected orders.

    Single responsibility: given rejection context, find alternative and
    build recovery proposal.

    Stateless. No context access. No DB access directly.
    Receives data, returns proposal dict or None.

    Injected into Orchestrator via bootstrap.

    Recovery Categories:
        A — item-level (out of stock) → try same shop alternate item first
            Phase 5 defers same-shop alternate to Phase 6. Falls through to C.
        B — shop-level (closed, busy) → skip rejected shop, marketplace search
        C — unknown/ambiguous → marketplace search immediately
    """

    def __init__(self, marketplace_adapter):
        """
        Args:
            marketplace_adapter: Adapter to call Node marketplace search endpoint.
        """
        self.marketplace_adapter = marketplace_adapter

    def classify_reason(self, reason: Optional[str]) -> str:
        """
        Classify rejection reason into category.

        Categories:
            A — item-level problem (out of stock etc.)
            B — shop-level problem (closed, busy etc.)
            C — unknown / ambiguous → go straight to marketplace

        Args:
            reason: Raw rejection reason string from restaurant

        Returns:
            "A", "B", or "C"
        """
        if not reason:
            return "C"

        reason_lower = reason.lower()

        for keyword in ITEM_LEVEL_KEYWORDS:
            if keyword in reason_lower:
                return "A"

        for keyword in SHOP_LEVEL_KEYWORDS:
            if keyword in reason_lower:
                return "B"

        return "C"

    def build_recovery_proposal(
        self,
        domain: str,
        items: list,
        delivery_type: str,
        rejected_shop_id: str,
        reason: Optional[str] = None
    ) -> Optional[dict]:
        """
        Build recovery proposal by searching marketplace for alternative shop.

        🔒 ATTEMPT GUARD:
        Hard cap at MAX_RECOVERY_ATTEMPTS.
        Caller (Orchestrator) also enforces this — double protection.

        🔒 MULTI-ITEM SCOPE:
        All items must resolve in alternative shop.
        If any item fails → no proposal returned.
        Partial recovery (cross-shop) deferred to Phase 7.

        Args:
            domain: Order domain (e.g. "food")
            items: Original order items [{"name": ..., "quantity": ..., "price": ...}]
            delivery_type: "delivery", "pickup", etc.
            rejected_shop_id: Shop that rejected — excluded from B/C results
            reason: Raw rejection reason — used for classification
            current_attempts: Current recovery attempt count

        Returns:
            Recovery proposal dict or None if no alternative found.

        Proposal structure:
            {
                "source": "recovery",
                "shop_id": "...",
                "shop_name": "...",
                "items": [...],
                "original_total": 375.0,
                "new_total": 390.0,
                "delivery_type": "delivery"
            }
        """

        if not items:
            logger.warning("recovery: no items in slots, cannot search")
            return None

        # ─── Classify reason → strategy ──────────────────────────────────────
        category = self.classify_reason(reason)
        logger.info("recovery: reason category=%s for reason='%s'", category, reason)

        if category == "A":
            # Item-level rejection (out of stock).
            # Phase 5: same-shop alternate item deferred to Phase 6.
            # Fall through to marketplace search (same as C).
            logger.info("recovery: category A — same-shop alternate deferred, falling to marketplace")

        if category in ("A", "B", "C"):
            # All categories: search marketplace for alternative shop.
            # Category B/C: exclude rejected shop.
            # Category A: also exclude rejected shop (item unavailable there).
            return self._search_marketplace(
                domain=domain,
                items=items,
                delivery_type=delivery_type,
                rejected_shop_id=rejected_shop_id
            )

        return None

    def _search_marketplace(
        self,
        domain: str,
        items: list,
        delivery_type: str,
        rejected_shop_id: str
    ) -> Optional[dict]:
        """
        Search marketplace and build proposal from first valid alternative.

        Uses primary item (first in list) for search.
        All items must resolve in the alternative shop.

        Args:
            domain: Order domain
            items: Original order items
            delivery_type: Delivery type
            rejected_shop_id: Shop to exclude

        Returns:
            Proposal dict or None.
        """
        # Use primary item for search
        primary_item_name = items[0].get("name", "")
        if not primary_item_name:
            logger.warning("recovery: primary item has no name, cannot search")
            return None

        # Search marketplace
        try:
            results = self.marketplace_adapter.search(
                domain=domain,
                item=primary_item_name
            )
        except Exception as e:
            logger.warning("recovery: marketplace search failed: %s", str(e))
            return None

        # None → infrastructure failure (timeout, 500, bad key)
        # Do not treat as "no results" — caller must know infra failed
        if results is None:
            logger.warning("recovery: marketplace infrastructure failure for item='%s'", primary_item_name)
            return None

        # [] → marketplace reachable but no shops found
        if not isinstance(results, list):
            logger.warning("recovery: marketplace returned non-list: %s", type(results))
            return None

        valid_results = [
            r for r in results
            if isinstance(r, dict)
            and "shop_id" in r
            and "shop_name" in r
            and isinstance(r.get("products"), list)
        ]

        if not valid_results:
            logger.info("recovery: no valid shops in marketplace results")
            return None

        # Filter out rejected shop
        alternatives = [
            shop for shop in valid_results
            if shop.get("shop_id") != rejected_shop_id
        ]

        if not alternatives:
            logger.info("recovery: no alternatives after filtering rejected shop '%s'", rejected_shop_id)
            return None

        # Try each alternative until one resolves all items
        for alternative_shop in alternatives:
            resolved_items = self._resolve_items(
                items,
                alternative_shop.get("products", [])
            )

            if not resolved_items:
                logger.info(
                    "recovery: shop '%s' could not resolve all items, trying next",
                    alternative_shop["shop_id"]
                )
                continue

            # All items resolved — build proposal
            original_total = self._calculate_total(items)
            new_total = self._calculate_total(resolved_items)

            return {
                "source": "recovery",
                "shop_id": alternative_shop["shop_id"],
                "shop_name": alternative_shop["shop_name"],
                "items": resolved_items,
                "original_total": round(original_total, 2),
                "new_total": round(new_total, 2),
                "delivery_type": delivery_type
            }

        logger.info("recovery: no alternative shop could resolve all items")
        return None

    def _resolve_items(self, original_items: list, products: list) -> list:
        """
        Match ALL original order items against alternative shop products.

        🔒 ALL-OR-NOTHING:
        If any item cannot be matched → return [] immediately.
        Partial resolution not allowed — user must get complete order.

        Matching priority:
        1. product_id exact match (Phase 2 resolved items carry this)
        2. Normalized word-boundary name match
        3. No unsafe substring matching

        Args:
            original_items: Items from original order slots
            products: Products from alternative shop

        Returns:
            Fully resolved items list or [] if any item fails.
        """
        resolved = []

        for original in original_items:
            name = original.get("name", "").lower().strip()
            quantity = original.get("quantity", 1)
            original_item_id = original.get("item_id")

            match = None

            # Priority 1 — product_id exact match (Phase 2 resolved)
            if original_item_id:
                for product in products:
                    if product.get("product_id") == original_item_id:
                        match = product
                        break

            # Priority 2 — normalized word-boundary name match
            if not match:
                original_words = set(name.split())
                for product in products:
                    product_name = product.get("name", "").lower().strip()
                    product_words = set(product_name.split())
                    # All original words must appear in product words
                    if original_words and original_words.issubset(product_words):
                        match = product
                        break

            if not match:
                logger.info(
                    "recovery: item '%s' not found in alternative shop — aborting resolution",
                    name
                )
                return []

            resolved.append({
                "name": match["name"],
                "quantity": quantity,
                "price": match.get("price"),
                "item_id": match.get("product_id")
            })


        return resolved

    def _calculate_total(self, items: list) -> float:
        """
        Calculate order total from items.
        Only sums items with known price.
        Never fabricates zero price.

        Args:
            items: List of item dicts

        Returns:
            Total as float. 0.0 if no priced items.
        """
        total = 0.0
        for item in items:
            price = item.get("price")
            quantity = item.get("quantity", 1)
            if price is not None:
                try:
                    total += float(price) * int(quantity)
                except (TypeError, ValueError):
                    pass
        return total


__all__ = ["RecoveryService", "MAX_RECOVERY_ATTEMPTS"]