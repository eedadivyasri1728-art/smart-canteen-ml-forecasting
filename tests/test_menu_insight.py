import json
from urllib.error import URLError

from app.services import text_generation_service as service
from app.services.text_generation_service import build_options, generate_menu_insight


def meal(meal_id, name, category, price=3.0, portions=10, veg=True):
    return {"meal_id": meal_id, "name": name, "category": category, "price": price, "is_veg": veg, "portions_remaining": portions}


SLOTS = [
    {"start": "12:00", "end": "12:15", "remaining": 5, "load_ratio": 0.8, "closed": False},
    {"start": "12:15", "end": "12:30", "remaining": 9, "load_ratio": 0.1, "closed": False},
    {"start": "11:00", "end": "11:15", "remaining": 9, "load_ratio": 0.0, "closed": True},
]


def test_options_prefer_distinct_categories_then_fill():
    meals = [meal(1, "A", "lunch"), meal(2, "B", "lunch", price=1), meal(3, "C", "snack"), meal(4, "D", "dessert")]
    names = [option["name"] for option in build_options(meals, [])]
    assert names == ["B", "C", "D"]
    only_lunch = [meal(i, f"L{i}", "lunch") for i in range(1, 6)]
    assert len(build_options(only_lunch, [])) == 3


def test_local_insight_skips_closed_and_sold_out(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    result = generate_menu_insight([meal(1, "Biryani", "lunch"), meal(2, "Gone", "snack", portions=0)], SLOTS)
    assert result["provider"] == "local" and not result["generated"]
    assert "12:15" in result["text"] and "Gone" not in result["text"]
    assert [o["name"] for o in result["options"]] == ["Biryani"]


def test_groq_text_is_used_when_available(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "key")
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self): return json.dumps({"model": "m", "choices": [{"message": {"content": " Try the biryani. "}}]}).encode()
    monkeypatch.setattr(service, "urlopen", lambda *a, **k: Response())
    result = generate_menu_insight([meal(1, "Biryani", "lunch")], SLOTS)
    assert result["generated"] and result["text"] == "Try the biryani." and result["provider"] == "groq"


def test_groq_failure_falls_back_to_local(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "key")
    def fail(*args, **kwargs):
        raise URLError("down")
    monkeypatch.setattr(service, "urlopen", fail)
    result = generate_menu_insight([meal(1, "Biryani", "lunch")], SLOTS)
    assert result["provider"] == "local" and "Biryani" in result["text"]
