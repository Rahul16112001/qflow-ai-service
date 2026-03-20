"""
app/core/presentation/response_builder.py

Owns ALL human text generation for the AI service.

🔒 BOUNDARY RULES:
- Orchestrator returns codes and state (never human text)
- This file converts codes → human readable strings
- message.py route calls this — nothing else touches message building
- Node receives human text and sends to Telegram

Input:  action, state, message_context, domain, data
Output: human readable string or None
"""


def build_message_context(
    action: str,
    state: str,
    message_context: str = None,
    domain: str = None,
    data: dict = None,
    confirmation_card: dict = None
) -> str | None:
    """
    Convert orchestrator codes into human readable message text.

    🔒 CONTRACT:
    - action + state are PRIMARY drivers — always present, always reliable
    - message_context is OPTIONAL hint only — builder never hard-depends on it
    - If orchestrator changes internal codes, action + state still work
    - data and domain reserved for future enrichment (e.g. item names, prep time)
    - Always returns str or None — never raises

    Priority order:
    1. Action-based (most specific — action is always present)
    2. State-based (reliable fallback — state is always present)
    3. message_context as secondary hint (only if action+state produced nothing)
    4. None if nothing matches
    """

    # ─── 1. Action-based (primary — highest priority) ────────────────────────

    if action == "CONFIRMATION_REQUIRED" and confirmation_card:
        lines = ["🧾 *Order Summary*\n"]

        for item in confirmation_card.get("items", []):
            name = item.get("name", "")
            qty = item.get("quantity", 1)
            unit_price = item.get("unit_price")
            line_total = item.get("line_total")

            if unit_price is not None and line_total is not None:
                lines.append(
                    f"• {name} x{qty} — ₹{line_total} (₹{unit_price} each)"
                )
            elif line_total is not None:
                lines.append(f"• {name} x{qty} — ₹{line_total}")
            else:
                lines.append(f"• {name} x{qty}")

        delivery_type = confirmation_card.get("delivery_type", "delivery")
        delivery_label = delivery_type.replace("_", " ").title()
        lines.append(f"\n🚚 Delivery: {delivery_label}")

        if "order_total" in confirmation_card:
            lines.append(f"💰 Total: ₹{confirmation_card['order_total']}")

        lines.append(f"💳 Payment: {confirmation_card.get('payment_method', 'COD')}")
        lines.append(
            f"⏱ Estimated time: {confirmation_card.get('estimated_time', '25-40 min')}"
        )

        lines.append("\nKya aap confirm karna chahte hain? (confirm / cancel)")

        return "\n".join(lines)

    if action == "NO_TRANSITION" and message_context == "SAME_ORDER_BLOCKED":
        return "⚠️ Pehle current order complete ya cancel karein, phir same order try karein."

    if action == "CANCELLED":
        return "❌ Order cancelled."

    if action == "SLOT_UPDATED":
        return "✅ Got it! Anything else?"

    if action == "ASK_DELIVERY_TYPE":
        return "🚚 Delivery lena hai ya pickup? (delivery / pickup)"

    if action == "BLOCKED_UNRELATED_INTENT":
        return "⚠️ Please complete or cancel current order first."

    # ─── 2. State-based (reliable fallback — state always present) ───────────

    if state == "IDLE":
        return "✅ Ready! What would you like to order?"

    if state == "ACTIVE_TASK":
        return "✅ Started. Tell me what you need..."

    if state == "WAITING_CONFIRMATION":
        return "📋 Please confirm your order."

    if state == "EXECUTING":
        return "⚙️ Processing. Please wait..."

    if state == "FAILURE":
        return "❌ Something went wrong. Please try again."

    # ─── 3. message_context as optional secondary hint ────────────────────────
    # Only reached if action + state produced nothing
    # Safe: if orchestrator changes these codes, sections 1+2 still work

    if message_context == "SHOW_SUMMARY_CONFIRM":
        return "📋 Please review your order and confirm."

    if message_context == "EXECUTION_READY":
        return "✅ Order confirmed! Creating your order..."

    # ─── 4. No match ─────────────────────────────────────────────────────────

    return None