"""iyzico istemcisi (#38). Yalnızca `requests` mock'lanır; gerçek sandbox'a gidilmez."""
import base64
import hashlib
import hmac
import json
from decimal import Decimal
from unittest import mock

import requests
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from orders import iyzico
from orders.models import Order, OrderItem

User = get_user_model()

API_KEY = "sandbox-api"
SECRET = "sandbox-secret"
BASE = "https://sandbox-api.example"
INIT_PATH = "/payment/iyzipos/checkoutform/initialize/auth/ecom"
RETRIEVE_PATH = "/payment/iyzipos/checkoutform/auth/ecom/detail"


def hmac_hex(text):
    return hmac.new(SECRET.encode(), text.encode(), hashlib.sha256).hexdigest()


def fake_response(payload, status_code=200):
    resp = mock.Mock(status_code=status_code)
    resp.text = payload if isinstance(payload, str) else json.dumps(payload)
    return resp


@override_settings(IYZICO_API_KEY=API_KEY, IYZICO_SECRET_KEY=SECRET,
                   IYZICO_BASE_URL=BASE, IYZICO_SUBMERCHANT_KEY="")
class InitializeTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="a@b.com", email="a@b.com", password="x")
        self.order = Order.objects.create(
            user=self.user, payment_method=Order.PaymentMethod.KART,
            subtotal=Decimal("400.00"), shipping_cost=Decimal("49.90"),
            total=Decimal("449.90"), full_name="Ayşe Nur Yılmaz", phone="05350000000",
            email="a@b.com", line1="Cadde 1", district="Kadıköy", city="İstanbul",
        )
        OrderItem.objects.create(order=self.order, product_title="Bluz", unit_price=Decimal("150.00"),
                                 quantity=2, line_total=Decimal("300.00"))
        OrderItem.objects.create(order=self.order, product_title="Tayt", unit_price=Decimal("100.00"),
                                 quantity=1, line_total=Decimal("100.00"))

    def _ok(self, token="tok-1"):
        conv = self.order.order_number
        return fake_response({
            "status": "success", "conversationId": conv, "token": token,
            "tokenExpireTime": 1800, "paymentPageUrl": f"https://pay.example?token={token}",
            "signature": hmac_hex(f"{conv}:{token}"),
        })

    def _call(self, response):
        with mock.patch("orders.iyzico.requests.post", return_value=response) as post:
            result = iyzico.initialize(self.order, callback_url="https://x/cb/", buyer_ip="1.2.3.4")
        return result, post

    def _sent_body(self, post):
        return json.loads(post.call_args.kwargs["data"].decode("utf-8"))

    def test_returns_token_and_payment_page(self):
        result, post = self._call(self._ok())
        self.assertEqual(result.token, "tok-1")
        self.assertEqual(result.payment_page_url, "https://pay.example?token=tok-1")
        self.assertEqual(post.call_args.args[0], BASE + INIT_PATH)

    def test_request_body_single_installment_fixed_identity_and_shipping_item(self):
        _, post = self._call(self._ok())
        body = self._sent_body(post)
        self.assertEqual(body["enabledInstallments"], [1])
        self.assertEqual(body["buyer"]["identityNumber"], "74300864791")
        self.assertEqual(body["buyer"]["name"], "Ayşe Nur")
        self.assertEqual(body["buyer"]["surname"], "Yılmaz")
        self.assertEqual(body["buyer"]["ip"], "1.2.3.4")
        self.assertEqual(body["callbackUrl"], "https://x/cb/")
        self.assertEqual(body["conversationId"], self.order.order_number)
        self.assertEqual(body["basketId"], self.order.order_number)
        self.assertEqual(body["price"], "449.9")
        self.assertEqual(body["paidPrice"], "449.9")
        self.assertEqual(body["currency"], "TRY")
        prices = [(i["name"], i["price"]) for i in body["basketItems"]]
        self.assertEqual(prices, [("Bluz", "300"), ("Tayt", "100"), ("Kargo", "49.9")])
        self.assertNotIn("subMerchantKey", body["basketItems"][0])

    def test_no_shipping_item_when_shipping_is_free(self):
        Order.objects.filter(pk=self.order.pk).update(shipping_cost=0, total=Decimal("400.00"))
        self.order.refresh_from_db()
        _, post = self._call(self._ok())
        body = self._sent_body(post)
        self.assertEqual([i["name"] for i in body["basketItems"]], ["Bluz", "Tayt"])
        self.assertEqual(body["price"], "400")

    @override_settings(IYZICO_SUBMERCHANT_KEY="sub-key")
    def test_submerchant_key_added_to_every_item_when_configured(self):
        _, post = self._call(self._ok())
        items = self._sent_body(post)["basketItems"]
        self.assertEqual({i["subMerchantKey"] for i in items}, {"sub-key"})
        self.assertEqual([i["subMerchantPrice"] for i in items], ["300", "100", "49.9"])

    def test_request_is_signed_with_iyzwsv2_over_the_exact_body(self):
        _, post = self._call(self._ok())
        headers = post.call_args.kwargs["headers"]
        body = post.call_args.kwargs["data"].decode("utf-8")
        rnd = headers["x-iyzi-rnd"]
        scheme, encoded = headers["Authorization"].split(" ")
        self.assertEqual(scheme, "IYZWSv2")
        expected = f"apiKey:{API_KEY}&randomKey:{rnd}&signature:{hmac_hex(rnd + INIT_PATH + body)}"
        self.assertEqual(base64.b64decode(encoded).decode(), expected)
        self.assertIsNotNone(post.call_args.kwargs.get("timeout"))

    def test_failure_response_raises(self):
        resp = fake_response({"status": "failure", "errorCode": "5077", "errorMessage": "subMerchantKey"})
        with self.assertRaises(iyzico.IyzicoError) as ctx:
            self._call(resp)
        self.assertEqual(ctx.exception.code, "5077")

    def test_invalid_signature_raises(self):
        resp = fake_response({"status": "success", "conversationId": self.order.order_number,
                              "token": "tok-1", "paymentPageUrl": "https://pay.example",
                              "signature": "0" * 64})
        with self.assertRaises(iyzico.IyzicoError):
            self._call(resp)

    def test_timeout_raises(self):
        with mock.patch("orders.iyzico.requests.post", side_effect=requests.Timeout):
            with self.assertRaises(iyzico.IyzicoError):
                iyzico.initialize(self.order, callback_url="https://x/cb/", buyer_ip="1.2.3.4")

    def test_non_json_server_error_raises(self):
        with self.assertRaises(iyzico.IyzicoError):
            self._call(fake_response("<html>502</html>", status_code=502))


@override_settings(IYZICO_API_KEY=API_KEY, IYZICO_SECRET_KEY=SECRET, IYZICO_BASE_URL=BASE)
class RetrieveTests(TestCase):
    def _success(self, **overrides):
        data = {
            "status": "success", "paymentStatus": "SUCCESS", "paymentId": "39334511",
            "currency": "TRY", "basketId": "AB-1", "conversationId": "AB-1",
            "price": 150.0, "paidPrice": 149.90, "token": "tok-1", "fraudStatus": 1,
        }
        # Sıra: paymentStatus:paymentId:currency:basketId:conversationId:paidPrice:price:token,
        # fiyatlar sondaki sıfırlar atılmış halde (150.0 -> "150").
        data["signature"] = hmac_hex("SUCCESS:39334511:TRY:AB-1:AB-1:149.9:150:tok-1")
        data.update(overrides)
        return fake_response(data)

    def _call(self, response):
        with mock.patch("orders.iyzico.requests.post", return_value=response) as post:
            result = iyzico.retrieve("tok-1", conversation_id="AB-1")
        return result, post

    def test_successful_payment_with_valid_signature(self):
        result, post = self._call(self._success())
        self.assertTrue(result.succeeded)
        self.assertEqual(result.payment_id, "39334511")
        self.assertEqual(result.paid_price, Decimal("149.9"))
        self.assertEqual(result.fraud_status, 1)
        self.assertEqual(post.call_args.args[0], BASE + RETRIEVE_PATH)
        body = json.loads(post.call_args.kwargs["data"].decode("utf-8"))
        self.assertEqual(body["token"], "tok-1")
        self.assertEqual(body["conversationId"], "AB-1")

    def test_tampered_response_is_not_a_success(self):
        result, _ = self._call(self._success(paidPrice=1.0))
        self.assertFalse(result.signature_valid)
        self.assertFalse(result.succeeded)

    def test_failure_without_signature_is_not_a_success(self):
        result, _ = self._call(fake_response({
            "status": "failure", "errorCode": "10051", "errorMessage": "Kart limiti yetersiz",
            "paymentStatus": "FAILURE",
        }))
        self.assertFalse(result.succeeded)
        self.assertEqual(result.error_code, "10051")

    def test_signed_payment_failure_is_not_a_success(self):
        resp = self._success(paymentStatus="FAILURE",
                             signature=hmac_hex("FAILURE:39334511:TRY:AB-1:AB-1:149.9:150:tok-1"))
        result, _ = self._call(resp)
        self.assertTrue(result.signature_valid)
        self.assertFalse(result.succeeded)

    def test_timeout_raises(self):
        with mock.patch("orders.iyzico.requests.post", side_effect=requests.Timeout):
            with self.assertRaises(iyzico.IyzicoError):
                iyzico.retrieve("tok-1", conversation_id="AB-1")

    def test_caller_can_shorten_the_timeout(self):
        with mock.patch("orders.iyzico.requests.post", return_value=self._success()) as post:
            iyzico.retrieve("tok-1", conversation_id="AB-1", timeout=(3, 5))
        self.assertEqual(post.call_args.kwargs["timeout"], (3, 5))


@override_settings(IYZICO_API_KEY=API_KEY, IYZICO_SECRET_KEY=SECRET, IYZICO_BASE_URL=BASE)
class ItemTransactionsTests(TestCase):
    def test_retrieve_reads_item_transactions(self):
        resp = fake_response({
            "status": "success", "paymentStatus": "SUCCESS", "paymentId": "39334511",
            "itemTransactions": [
                {"itemId": "I7", "paymentTransactionId": "41000001", "paidPrice": 400.0},
                {"itemId": "KARGO", "paymentTransactionId": "41000002", "paidPrice": 49.9},
            ],
        })
        with mock.patch("orders.iyzico.requests.post", return_value=resp):
            result = iyzico.retrieve("tok-1", conversation_id="AB-1")
        self.assertEqual(result.item_transactions, (
            iyzico.ItemTransaction("I7", "41000001", Decimal("400")),
            iyzico.ItemTransaction("KARGO", "41000002", Decimal("49.9")),
        ))

    def test_malformed_item_transactions_are_ignored(self):
        resp = fake_response({"status": "success", "itemTransactions": [{"itemId": "I7"}]})
        with mock.patch("orders.iyzico.requests.post", return_value=resp):
            result = iyzico.retrieve("tok-1", conversation_id="AB-1")
        self.assertEqual(result.item_transactions, ())


@override_settings(IYZICO_API_KEY=API_KEY, IYZICO_SECRET_KEY=SECRET, IYZICO_BASE_URL=BASE)
class CancelPaymentTests(TestCase):
    def _call(self, payload):
        with mock.patch("orders.iyzico.requests.post", return_value=fake_response(payload)) as post:
            reference = iyzico.cancel_payment("39334511", conversation_id="AB-1")
        return reference, post

    def test_success_returns_cancel_reference(self):
        reference, post = self._call({
            "status": "success", "paymentId": "39334511", "conversationId": "AB-1",
            "price": 449.9, "currency": "TRY", "cancelHostReference": "mock-cancel-1",
        })
        self.assertEqual(reference, "mock-cancel-1")
        self.assertEqual(post.call_args.args[0], BASE + "/payment/cancel")
        body = json.loads(post.call_args.kwargs["data"].decode("utf-8"))
        self.assertEqual(body, {"locale": "tr", "conversationId": "AB-1", "paymentId": "39334511"})

    def test_rejection_raises_rejected_with_code(self):
        with self.assertRaises(iyzico.IyzicoRejected) as ctx:
            self._call({"status": "failure", "errorCode": "5086",
                        "errorMessage": "Ödeme kaydı bulunamadı"})
        self.assertEqual(ctx.exception.code, "5086")

    def test_response_for_another_payment_is_not_a_success(self):
        with self.assertRaises(iyzico.IyzicoError) as ctx:
            self._call({"status": "success", "paymentId": "99999999"})
        self.assertNotIsInstance(ctx.exception, iyzico.IyzicoRejected)

    def test_timeout_is_not_a_rejection(self):
        with mock.patch("orders.iyzico.requests.post", side_effect=requests.Timeout):
            with self.assertRaises(iyzico.IyzicoError) as ctx:
                iyzico.cancel_payment("39334511", conversation_id="AB-1")
        self.assertNotIsInstance(ctx.exception, iyzico.IyzicoRejected)


@override_settings(IYZICO_API_KEY=API_KEY, IYZICO_SECRET_KEY=SECRET, IYZICO_BASE_URL=BASE)
class RefundTransactionTests(TestCase):
    def _success(self, **overrides):
        data = {
            "status": "success", "paymentId": "39334511", "paymentTransactionId": "41000002",
            "price": 49.9, "currency": "TRY", "conversationId": "AB-1",
            "refundHostReference": "mock-refund-2",
            # Sıra: paymentId:price:currency:conversationId (research/05 §4).
            "signature": hmac_hex("39334511:49.9:TRY:AB-1"),
        }
        data.update(overrides)
        return data

    def _call(self, payload):
        with mock.patch("orders.iyzico.requests.post", return_value=fake_response(payload)) as post:
            reference = iyzico.refund_transaction(
                "41000002", Decimal("49.90"), conversation_id="AB-1")
        return reference, post

    def test_signed_success_returns_refund_reference(self):
        reference, post = self._call(self._success())
        self.assertEqual(reference, "mock-refund-2")
        self.assertEqual(post.call_args.args[0], BASE + "/payment/refund")
        body = json.loads(post.call_args.kwargs["data"].decode("utf-8"))
        self.assertEqual(body["paymentTransactionId"], "41000002")
        self.assertEqual(body["price"], "49.9")
        self.assertEqual(body["currency"], "TRY")

    def test_invalid_signature_raises(self):
        with self.assertRaises(iyzico.IyzicoError):
            self._call(self._success(signature="bozuk"))

    def test_refunded_amount_different_from_requested_raises(self):
        with self.assertRaises(iyzico.IyzicoError):
            self._call(self._success(price=10.0, signature=hmac_hex("39334511:10:TRY:AB-1")))

    def test_rejection_raises_rejected_with_code(self):
        with self.assertRaises(iyzico.IyzicoRejected) as ctx:
            self._call({"status": "failure", "errorCode": "10237",
                        "errorMessage": "Debit kart işlemlerinde iade yapılamaz"})
        self.assertEqual(ctx.exception.code, "10237")
