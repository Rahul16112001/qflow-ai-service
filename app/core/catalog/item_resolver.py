"""
app/core/catalog/item_resolver.py
ItemResolver — Catalog Item Resolution

Responsibility:
- Take raw items from slot extractor (name + quantity)
- Resolve each against live shop catalog via CatalogService
- Return resolved items (with item_id + price) and unresolved names separately
- Never silently drop unresolved items
- Never raise — failures go to unresolved list

Resolution priority:
1. price_hint present → pick candidate with closest price
2. variant_hint present → pick candidate whose name contains hint
3. Neither → pick first available candidate
4. No available candidates → add name to unresolved

Layer boundary:
Orchestrator → ItemResolver → CatalogService → HTTPCatalogAdapter → Node Backend
"""

from app.core.catalog.catalog_service import CatalogService


class ItemResolver:
    """
    Resolves raw item names against live shop catalog.

    Single responsibility: convert {name, quantity} → {item_id, name, quantity, price}

    Injected dependency: CatalogService
    No orchestrator. No context. No identity. Pure catalog logic.
    """

    def __init__(self, catalog_service: CatalogService):
        self._catalog = catalog_service

    def resolve(
        self,
        shop_id: str,
        raw_items: list
    ) -> tuple:  # (resolved, unresolved, catalog_available)
        """
        Resolve raw items against shop catalog.

        Args:
            shop_id: Shop to resolve against
            raw_items: List of dicts with keys: name, quantity
                       Optional keys: price_hint (float), variant_hint (str)

        Returns:
            (resolved, unresolved)
            resolved: list of dicts — {item_id, name, quantity, price}
            unresolved: list of str — item names that could not be resolved
        """
        if not isinstance(raw_items, list):
            return [], [], True

        resolved = []
        unresolved = []

        for raw_item in raw_items:
            try:
                name = raw_item.get("name", "")
                quantity = raw_item.get("quantity", 1)
                price_hint = raw_item.get("price_hint")
                variant_hint = raw_item.get("variant_hint")

                if not name:
                    continue

                # Fetch all available candidates for this item name from shop
                candidates = self._catalog.get_candidates_by_shop(shop_id, name)

                # None means catalog unreachable — treat entire call as unreachable
                # Consistency rule: do not partially resolve when catalog is down
                if candidates is None:
                    return [], [], False

                available = [c for c in candidates if getattr(c, "availability", False) is True]

                if not available:
                    if name not in unresolved:
                        unresolved.append(name)
                    continue

                # Resolution priority
                candidate = self._pick_candidate(available, price_hint, variant_hint)

                resolved.append({
                    "item_id": candidate.product_id,
                    "name": candidate.product_name,
                    "quantity": quantity,
                    "price": candidate.price
                })

            except Exception:
                name = raw_item.get("name", "unknown")
                if name not in unresolved:
                    unresolved.append(name)

        return resolved, unresolved, True

    def _pick_candidate(self, available, price_hint, variant_hint):
        """
        Pick best candidate from available list.

        Priority:
        1. price_hint → closest price match
        2. variant_hint → name contains hint string
        3. default → first available (index _0 contract)

        Args:
            available: Non-empty list of ProductCandidate (pre-filtered for availability)
            price_hint: float or None
            variant_hint: str or None

        Returns:
            Single ProductCandidate
        """
        # Priority 1 — price hint: pick candidate with closest price
        if price_hint is not None:
            try:
                return min(available, key=lambda c: abs(c.price - float(price_hint)))
            except Exception:
                pass  # Fall through to next priority

        # Priority 2 — variant hint: pick first candidate whose name contains hint
        if variant_hint is not None:
            hint_lower = variant_hint.lower()
            for candidate in available:
                if hint_lower in candidate.product_name.lower():
                    return candidate
            # Hint not matched — fall through to default

        # Priority 3 — default: first available candidate
        return available[0]


__all__ = ["ItemResolver"]