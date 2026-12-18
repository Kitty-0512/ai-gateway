"""离线电商数据与参考查询测试；不需要 MySQL 或模型密钥。"""
import sqlite3
import unittest
from pathlib import Path
import json

from app.services.sql.seed_ecommerce_data import _frames


class EcommerceDatasetTests(unittest.TestCase):
    def setUp(self):
        self.frames = _frames()
        self.db = sqlite3.connect(":memory:")
        for name, frame in self.frames.items():
            frame.to_sql("ds_ec_" + name, self.db, index=False)

    def tearDown(self):
        self.db.close()

    def test_referential_integrity(self):
        products = set(self.frames["products"]["product_id"])
        orders = set(self.frames["orders"]["order_id"])
        self.assertEqual(len(self.frames["orders"]), 180)
        self.assertEqual(len(self.frames["order_items"]), 180)
        self.assertTrue(set(self.frames["order_items"]["product_id"]).issubset(products))
        self.assertTrue(set(self.frames["order_items"]["order_id"]).issubset(orders))

    def test_reference_queries(self):
        cases = json.loads(
            (Path(__file__).resolve().parents[1] / "eval" / "ecommerce_cases.json")
            .read_text(encoding="utf-8")
        )
        for case in cases:
            with self.subTest(question=case["question"]):
                rows = self.db.execute(case["reference_sql"]).fetchall()
                self.assertTrue(rows)


if __name__ == "__main__":
    unittest.main()
