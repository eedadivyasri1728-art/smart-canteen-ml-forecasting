from datetime import date, timedelta
import csv
import random
from pathlib import Path

from app.extensions import db
from app.models import DailyMenu, DemandHistory, Meal, ReservationItem, TimeSlot

MENU = [
    ("Masala Dosa", "breakfast", 2.25, True, "Crisp dosa with potato masala"),
    ("Idli Sambar", "breakfast", 1.75, True, "Steamed idli, warm sambar and chutney"),
    ("Veg Biryani", "lunch", 3.50, True, "Fragrant rice with seasonal vegetables"),
    ("Paneer Wrap", "lunch", 3.25, True, "Grilled paneer with mint yogurt"),
    ("Chicken Rice Bowl", "lunch", 4.25, False, "Spiced chicken, rice and fresh salad"),
    ("Dal Khichdi", "lunch", 2.75, True, "Comforting lentils and rice"),
    ("Samosa", "snack", 0.75, True, "Crisp potato pastry"),
    ("Filter Coffee", "beverage", 0.50, True, "South Indian filter coffee"),
    ("Fresh Lime Soda", "beverage", 1.00, True, "Fresh lime, soda and mint"),
    ("Chocolate Brownie", "dessert", 1.25, True, "Warm cocoa brownie"),
    ("Full English Breakfast", "breakfast", 4.50, False, "Egg, grilled tomato, mushrooms, baked beans and toast"),
    ("Scrambled Eggs on Toast", "breakfast", 2.50, True, "Soft scrambled eggs served on toasted bread"),
    ("Porridge with Berries", "breakfast", 2.00, True, "Warm oats topped with seasonal berries and honey"),
    ("Sausage and Egg Muffin", "breakfast", 2.75, False, "Grilled sausage and egg in a toasted muffin"),
    ("Fish and Chips", "lunch", 4.75, False, "Crisp battered fish with chips and tartare sauce"),
    ("Chicken Tikka Masala with Rice", "lunch", 4.50, False, "Mild tomato and cream curry served with rice"),
    ("Shepherd's Pie", "lunch", 4.25, False, "Slow-cooked minced lamb topped with mashed potato"),
    ("Macaroni Cheese", "lunch", 3.75, True, "Macaroni in a creamy cheddar sauce"),
    ("Baked Potato with Beans and Cheddar", "lunch", 3.50, True, "Jacket potato topped with baked beans and cheddar"),
    ("Chicken Caesar Wrap", "lunch", 3.75, False, "Chicken, lettuce and Caesar dressing in a soft wrap"),
    ("Cheese and Tomato Toastie", "snack", 1.75, True, "Toasted bread filled with melted cheese and tomato"),
    ("Tuna Mayo Sandwich", "snack", 2.00, False, "Tuna mayonnaise and crisp lettuce in soft bread"),
    ("Sausage Roll", "snack", 1.50, False, "Seasoned sausage wrapped in flaky pastry"),
    ("Chips", "snack", 1.25, True, "Golden seasoned potato chips"),
    ("Baked Beans on Toast", "snack", 1.50, True, "Warm tomato beans served over toasted bread"),
    ("English Breakfast Tea", "beverage", 0.50, True, "Black tea served with milk on request"),
    ("Hot Chocolate", "beverage", 1.25, True, "Warm chocolate drink topped with cocoa"),
    ("Apple Crumble", "dessert", 1.75, True, "Baked apples with a crisp oat crumble topping"),
    ("Sticky Toffee Pudding", "dessert", 2.00, True, "Soft date sponge with warm toffee sauce"),
    ("Scone with Jam and Cream", "dessert", 1.50, True, "Plain scone served with fruit jam and cream"),
]


def seed_demo():
    meals = []
    for name, category, price, is_veg, description in MENU:
        meal = Meal.query.filter_by(name=name).first()
        if meal is None:
            meal = Meal(name=name, category=category, price=price, is_veg=is_veg, description=description)
            db.session.add(meal)
        else:
            old_price = float(meal.price)
            new_price = float(price)
            if old_price and old_price != new_price:
                for item in ReservationItem.query.filter_by(meal_id=meal.id).all():
                    item.unit_price = round(float(item.unit_price) * new_price / old_price, 2)
            meal.price = price
            meal.category = category
            meal.is_veg = is_veg
            meal.description = description
        meals.append(meal)
    if not TimeSlot.query.first():
        from datetime import time
        for minutes in range(11 * 60, 14 * 60 + 46, 15):
            start = time(minutes // 60, minutes % 60)
            end_minutes = minutes + 15
            db.session.add(TimeSlot(start_time=start, end_time=time(end_minutes // 60, end_minutes % 60), capacity=30))
    db.session.flush()
    rng = random.Random(41)
    start_day = date.today() - timedelta(days=90)
    for offset in range(90):
        day = start_day + timedelta(days=offset)
        weekday_factor = [1.0, 1.02, 1.05, 1.03, 0.90, 0.55, 0.25][day.weekday()]
        for meal in meals:
            if DemandHistory.query.filter_by(date=day, meal_id=meal.id).first():
                continue
            level = {"lunch": 80, "breakfast": 55, "snack": 60, "beverage": 95, "dessert": 30}[meal.category]
            quantity = max(0, round(level * weekday_factor * rng.uniform(0.86, 1.14)))
            db.session.add(DemandHistory(date=day, meal_id=meal.id, quantity_sold=quantity, day_of_week=day.weekday()))
    for offset in range(2):
        menu_date = date.today() + timedelta(days=offset)
        for meal in meals:
            if not DailyMenu.query.filter_by(menu_date=menu_date, meal_id=meal.id).first():
                qty = 70 if meal.category in ("lunch", "beverage") else 45
                db.session.add(DailyMenu(menu_date=menu_date, meal=meal, portions_total=qty, portions_remaining=qty))
    db.session.commit()
    export_demand_dataset()


def export_demand_dataset():
    """Write the exact training rows to a portable CSV for inspection and reuse."""
    dataset_path = Path(__file__).resolve().parents[2] / "data" / "demand_history.csv"
    dataset_path.parent.mkdir(parents=True, exist_ok=True)
    rows = db.session.execute(db.text("SELECT h.date, h.meal_id, m.name AS meal_name, m.category, m.price, m.is_veg, h.quantity_sold, h.day_of_week, h.is_exam_week, h.is_holiday FROM demand_history h JOIN meals m ON m.id=h.meal_id ORDER BY h.date, h.meal_id")).mappings()
    with dataset_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["date", "meal_id", "meal_name", "category", "price", "is_veg", "quantity_sold", "day_of_week", "is_exam_week", "is_holiday"])
        writer.writeheader()
        writer.writerows(rows)
