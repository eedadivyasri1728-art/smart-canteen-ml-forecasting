"""Optional Groq text generation with deterministic local fallback."""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MAX_OPTIONS = 3
SYSTEM_PROMPT = (
    "You are a concise, friendly campus canteen guide. Use only the supplied menu and pickup facts. "
    "Suggest one or two available dishes and a lower-load pickup window. Never invent nutrition, "
    "ingredients, popularity, prices, or availability. Reply in at most 3 short sentences."
)


def generate_menu_insight(meals, slots):
    available = [meal for meal in meals if meal["portions_remaining"] > 0]
    quiet_slots = _quiet_slots(slots)
    options = build_options(available, quiet_slots)
    fallback = _fallback(available, quiet_slots)
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if api_key:
        result = _ask_groq(api_key, available, quiet_slots)
        if result:
            return {"text": result["text"], "options": options, "generated": True, "provider": "groq", "model": result["model"]}
    return {"text": fallback, "options": options, "generated": False, "provider": "local"}


def _quiet_slots(slots):
    open_slots = (slot for slot in slots if slot["remaining"] > 0 and not slot.get("closed"))
    return sorted(open_slots, key=lambda slot: slot["load_ratio"])[:2]


def _reasons(meal):
    reasons = []
    if meal["price"] <= 2:
        reasons.append("Budget friendly")
    if meal["is_veg"]:
        reasons.append("Vegetarian")
    if meal["portions_remaining"] >= 20:
        reasons.append("Plenty available")
    return reasons


def _option(meal, window, reasons):
    return {
        "meal_id": meal["meal_id"], "name": meal["name"], "category": meal["category"],
        "description": meal.get("description") or "Prepared by the canteen.", "price": meal["price"],
        "is_veg": meal["is_veg"], "portions_remaining": meal["portions_remaining"], "reasons": reasons,
        "slot": {"start": window["start"], "end": window["end"], "remaining": window["remaining"]} if window else None,
    }


def build_options(available, quiet_slots):
    """Pick up to three dishes, preferring a different category for each."""
    ranked = sorted(available, key=lambda meal: (meal["portions_remaining"] < 5, meal["price"]))
    options, seen_categories = [], set()
    for meal in ranked:
        if meal["category"] in seen_categories:
            continue
        seen_categories.add(meal["category"])
        window = quiet_slots[len(options) % len(quiet_slots)] if quiet_slots else None
        options.append(_option(meal, window, _reasons(meal)))
        if len(options) == MAX_OPTIONS:
            return options
    chosen = {item["meal_id"] for item in options}
    for meal in ranked:
        if len(options) == MAX_OPTIONS:
            break
        if meal["meal_id"] not in chosen:
            options.append(_option(meal, None, []))
    return options


def _facts(available, quiet_slots):
    return {
        "meals": [{"name": meal["name"], "category": meal["category"], "price_gbp": meal["price"], "vegetarian": meal["is_veg"], "portions_left": meal["portions_remaining"]} for meal in available],
        "quieter_pickup_windows": [{"start": slot["start"], "end": slot["end"], "load_ratio": slot["load_ratio"], "spots_left": slot["remaining"]} for slot in quiet_slots],
    }


def _ask_groq(api_key, available, quiet_slots):
    """Return {"text", "model"} from Groq, or None when the call fails or is empty."""
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    body = json.dumps({
        **({"reasoning_effort": "low"} if "gpt-oss" in model else {}),
        "model": model, "temperature": 0.4, "max_tokens": 700,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(_facts(available, quiet_slots), ensure_ascii=False)},
        ],
    }).encode("utf-8")
    request = Request(GROQ_URL, data=body, method="POST", headers={
        "Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "User-Agent": "SmartCanteen/1.0",
    })
    try:
        with urlopen(request, timeout=12) as response:
            payload = json.loads(response.read().decode("utf-8"))
        text = payload["choices"][0]["message"]["content"].strip()
    except (HTTPError, URLError, TimeoutError, KeyError, IndexError, ValueError, OSError):
        return None
    return {"text": text[:900], "model": payload.get("model", model)} if text else None


def _fallback(meals, slots):
    suggestions = ", ".join(meal["name"] for meal in meals[:2]) or "today’s available dishes"
    window = slots[0] if slots else None
    if window:
        return f"For your break, take a look at {suggestions}. {window['start']}–{window['end']} currently has a lighter load, with {window['remaining']} spots left."
    return f"For your break, take a look at {suggestions}. Pickup availability can change as reservations come in."
