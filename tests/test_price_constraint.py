"""Price phrases keep their operator in product matching. Run: python -m pytest tests/test_price_constraint.py"""
from src.data_manager import ProductDataManager as D


def test_operators():
    assert D._price_constraint("أقل من 500 دولار") == {"op": "max", "amount": 500.0}
    assert D._price_constraint("بحد أقصى 200 دولار") == {"op": "max", "amount": 200.0}
    assert D._price_constraint("أكثر من 500 دولار") == {"op": "min", "amount": 500.0}
    assert D._price_constraint("حوالي 300 دولار") == {"op": "approx", "amount": 300.0}
    assert D._price_constraint("٣٠٠ دولار") == {"op": "max", "amount": 300.0}
    assert D._price_constraint(250) == {"op": "max", "amount": 250.0}


def test_floor_is_not_a_ceiling():
    dm = D(device_type="phone")
    assert all(p["price"] >= 500 for p in dm.filter_products({"Brand": "samsung", "Price": "أكثر من 500 دولار"}))
    assert all(270 <= p["price"] <= 330 for p in dm.filter_products({"Brand": "samsung", "Price": "حوالي 300 دولار"}))


def test_budget_relaxation_is_bounded():
    dm = D(device_type="phone")
    for p in dm.get_ranked_matches({"Brand": "samsung", "RAM": 4, "Price": 150}, top_n=10):
        assert p["price"] <= 165
