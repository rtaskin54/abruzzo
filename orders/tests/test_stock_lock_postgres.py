"""Stok kilidi sorgusu Postgres'te çalışmalı.

Testler SQLite'ta koşar ve SQLite FOR UPDATE'i yok sayar; bu yüzden Postgres'in
"FOR UPDATE cannot be applied to the nullable side of an outer join" hatası
(prod'da her siparişi 500'e düşürdü) burada sorguyu çalıştırarak yakalanamaz.
Bunun yerine sorgu, bağlantı açmadan PostgreSQL derleyicisiyle SQL'e çevrilir:
kilit yalnızca varyant tablosuna konmalı, boş olabilen size/color join'lerine değil.
"""
import copy

from django.db import connection
from django.db.backends.postgresql.base import DatabaseWrapper as PostgresWrapper
from django.test import SimpleTestCase

from orders.services import lock_variants


class StockLockPostgresSQLTests(SimpleTestCase):
    def test_locks_only_variant_rows_not_the_outer_joined_tables(self):
        settings_dict = copy.deepcopy(connection.settings_dict)
        settings_dict["ENGINE"] = "django.db.backends.postgresql"
        pg = PostgresWrapper(settings_dict)
        pg.get_autocommit = lambda: False  # "transaction içindeyiz": derleyici bağlantı açmasın

        sql, _ = lock_variants([1, 2]).query.get_compiler(connection=pg).as_sql()

        self.assertIn('LEFT OUTER JOIN "catalog_size"', sql)  # select_related hâlâ tek sorgu
        self.assertTrue(sql.endswith('FOR UPDATE OF "catalog_productvariant"'), sql)
