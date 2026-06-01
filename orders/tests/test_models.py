from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from orders.models import Order, OrderItem, generate_order_number

User = get_user_model()
PW = "Str0ngPass!23"


class OrderNumberTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="m@b.com", email="m@b.com", password=PW)

    def test_format_is_ab_date_suffix(self):
        num = generate_order_number()
        self.assertRegex(num, r"^AB-\d{8}-[A-Z0-9]{4}$")

    def test_save_autofills_unique_order_number(self):
        o1 = Order.objects.create(user=self.user, payment_method=Order.PaymentMethod.HAVALE,
                                   full_name="A", phone="1", email="a@b.com",
                                   line1="x", district="d", city="c")
        o2 = Order.objects.create(user=self.user, payment_method=Order.PaymentMethod.HAVALE,
                                   full_name="B", phone="2", email="b@b.com",
                                   line1="y", district="d", city="c")
        self.assertTrue(o1.order_number)
        self.assertNotEqual(o1.order_number, o2.order_number)

    def test_order_number_not_overwritten_on_update(self):
        order = Order.objects.create(user=self.user, payment_method=Order.PaymentMethod.HAVALE,
                                     full_name="A", phone="1", email="a@b.com",
                                     line1="x", district="d", city="c")
        original = order.order_number
        order.note = "güncellendi"
        order.save()
        order.refresh_from_db()
        self.assertEqual(order.order_number, original)

    def test_status_defaults_to_pending(self):
        order = Order.objects.create(user=self.user, payment_method=Order.PaymentMethod.HAVALE,
                                     full_name="A", phone="1", email="a@b.com",
                                     line1="x", district="d", city="c")
        self.assertEqual(order.status, Order.Status.PENDING)


class OrderItemTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="m@b.com", email="m@b.com", password=PW)

    def test_str_and_fields(self):
        order = Order.objects.create(user=self.user, payment_method=Order.PaymentMethod.KAPIDA,
                                     full_name="A", phone="1", email="a@b.com",
                                     line1="x", district="d", city="c")
        item = OrderItem.objects.create(order=order, product_title="Elbise",
                                        size="M", color="Siyah",
                                        unit_price=Decimal("199.90"), quantity=2,
                                        line_total=Decimal("399.80"))
        self.assertEqual(str(item), "Elbise × 2")
        self.assertEqual(order.items.count(), 1)
