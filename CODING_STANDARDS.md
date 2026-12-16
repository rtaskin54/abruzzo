# Coding standards

Judgement calls the reviewer enforces. A rule a tool can check lives as a test or lint instead (e.g. `orders/tests/test_payment_method_rule.py`, `core/test_import_direction.py`).

## Tests

### Expected values are fixed, never recomputed

A test states the expected amount, count or date as a literal. It does not rebuild it from the code's own inputs with the code's own formula: a test that repeats the formula shares its bugs and can never go red on them.

```python
# Recomputes the formula: passes even if the total is wrong
self.assertEqual(order.total, order.subtotal + order.shipping_cost + Decimal("29.90"))

# Fixed value worked out by hand from the fixture
self.assertEqual(order.total, Decimal("279.80"))
```

Named constants the code also reads (`core/pricing.py`'s threshold and fees) are fine as inputs to set up a case. The assertion's expected value is still a literal.
