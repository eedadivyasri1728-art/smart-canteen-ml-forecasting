"""Optional Groq text generation with deterministic local fallback."""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def generate_menu_insight(meals, slots):
    available = [meal for meal in meals if meal["portions_remaining"] > 0]
    quiet_slots = sorted((slot for slot in slots if slot["remaining"] > 0 and not slot.get("closed")), key=lambda slot: slot["load_ratio"])[:2]
    fallback = _fallback(available, quiet_slots)
    # Return several concrete options so the client can render each dish and
    # pickup window separately instead of squeezing them into a prose sentence.
    ranked = sorted(available, key=lambda meal: (meal["portions_remaining"] < 5, meal["price"]))
    options = []
    seen_categories = set()
    for meal in ranked:
        if meal["category"] in seen_categories and len(options) < 3:
            continue
        seen_categories.add(meal["category"])
        window = quiet_slots[len(options) % len(quiet_slots)] if quiet_slots else None
        reasons = []
        if meal["price"] <= 2:
            reasons.append("Budget friendly")
        if meal["is_veg"]:
            reasons.append("Vegetarian")
        if meal["portions_remaining"] >= 20:
            reasons.append("Plenty available")
        options.append({
            "meal_id": meal["meal_id"], "name": meal["name"],
            "category": meal["category"], "description": meal.get("description") or "Prepared by the canteen.", "price": meal["price"],
            "is_veg": meal["is_veg"], "portions_remaining": meal["portions_remaining"],
            "reasons": reasons,
            "slot": {"start": window["start"], "end": window["end"], "remaining": window["remaining"]} if window else None,
        })
        if len(options) == 3:
            break
    if len(options) < 3:
        for meal in ranked:
            if meal["meal_id"] not in {item["meal_id"] for item in options}:
                options.append({"meal_id": meal["meal_id"], "name": meal["name"], "category": meal["category"], "description": meal.get("description") or "Prepared by the canteen.", "price": meal["price"], "is_veg": meal["is_veg"], "portions_remaining": meal["portions_remaining"], "reasons": [], "slot": None})
            if len(options) == 3:
                break
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        return {"text": fallback, "options": options, "generated": False, "provider": "local"}

    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    facts = {
        "meals": [{"name": meal["name"], "category": meal["category"], "price_gbp": meal["price"], "vegetarian": meal["is_veg"], "portions_left": meal["portions_remaining"]} for meal in available],
        "quieter_pickup_windows": [{"start": slot["start"], "end": slot["end"], "load_ratio": slot["load_ratio"], "spots_left": slot["remaining"]} for slot in quiet_slots],
    }
    request_options = {"reasoning_effort": "low"} if "gpt-oss" in model else {}
    body = json.dumps({
        **request_options,
        "model": model,
        "temperature": 0.4,
        "max_tokens": 700,
        "messages": [
            {"role": "system", "content": "You are a concise, friendly campus canteen guide. Use only the supplied menu and pickup facts. Suggest one or two available dishes and a lower-load pickup window. Never invent nutrition, ingredients, popularity, prices, or availability. Reply in at most 3 short sentences."},
            {"role": "user", "content": json.dumps(facts, ensure_ascii=False)},
        ],
    }).encode("utf-8")
    request = Request("https://api.groq.com/openai/v1/chat/completions", data=body, headers={
        "Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "User-Agent": "SmartCanteen/1.0",
    }, method="POST")
    try:
        with urlopen(request, timeout=12) as response:
            payload = json.loads(response.read().decode("utf-8"))
        generated = payload["choices"][0]["message"]["content"].strip()
        if generated:
            return {"text": generated[:900], "options": options, "generated": True, "provider": "groq", "model": payload.get("model", model)}
    except (HTTPError, URLError, TimeoutError, KeyError, IndexError, ValueError, OSError):
        pass
    return {"text": fallback, "options": options, "generated": False, "provider": "local"}


def _fallback(meals, slots):
    suggestions = ", ".join(meal["name"] for meal in meals[:2]) or "today’s available dishes"
    window = slots[0] if slots else None
    if window:
        return f"For your break, take a look at {suggestions}. {window['start']}–{window['end']} currently has a lighter load, with {window['remaining']} spots left."
    return f"For your break, take a look at {suggestions}. Pickup availability can change as reservations come in."
