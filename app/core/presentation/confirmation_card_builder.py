"""
ConfirmationCardBuilder — Phase 3

Responsibility:
- Build human-readable confirmation card from resolved slots
- Shown to user at WAITING_CONFIRMATION before order is placed
- Never shows false data — unknown price omitted, not zeroed

Rules:
- item with price → show unit_price and line_total
- item without price → omit price fields, show name + quantity only
- order_total → sum only items with known price
- estimated_time → "25-40 min" static default (Phase 4 adds dynamic)
- payment_method → "COD" hardcoded

Layer boundary:
Orchestrator → ConfirmationCardBuilder
No catalog. No context. No identity. Pure presentation logic.
"""


class ConfirmationCardBuilder:
    """
    Builds confirmation card from slots.

    Single responsibility: convert slots dict → confirmation card dict.

    Injected into Orchestrator via bootstrap.
    No dependencies. Stateless. Pure function wrapper.
    """

    def build(self, slots: dict) -> dict:
        """
        Build confirmation card from slots.

        Args:
            slots: dict containing items, delivery_type

        Returns:
            dict with keys:
                items: list of line items
                delivery_type: str
                order_total: float (only present if at least one item has known price)
                payment_method: str
                estimated_time: str
        """
        if not slots or not isinstance(slots, dict):
            return {
                "items": [],
                "delivery_type": "delivery",
                "payment_method": "COD",
                "estimated_time": "25-40 min"
            }

        raw_items = slots.get("items", [])
        delivery_type = slots.get("delivery_type", "delivery")

        line_items = []
        order_total = 0.0
        has_priced_items = False

        for item in raw_items:
            name = item.get("name", "")
            quantity = item.get("quantity", 1) or 1
            price = item.get("price")

            if price is not None:
                try:
                    unit_price = float(price)
                    line_total = round(unit_price * quantity, 2)
                    order_total += line_total
                    line_items.append({
                        "name": name,
                        "quantity": quantity,
                        "unit_price": unit_price,
                        "line_total": line_total
                    })
                    has_priced_items = True
                except (TypeError, ValueError):
                    # Price field exists but not numeric — treat as unknown
                    line_items.append({
                        "name": name,
                        "quantity": quantity
                    })
            else:
                # No price — catalog was unreachable or item unresolved
                line_items.append({
                    "name": name,
                    "quantity": quantity
                })

        card = {
            "items": line_items,
            "delivery_type": delivery_type,
            "payment_method": "COD",
            "estimated_time": "25-40 min"
        }

        if has_priced_items:
            card["order_total"] = round(order_total, 2)

        return card


__all__ = ["ConfirmationCardBuilder"]