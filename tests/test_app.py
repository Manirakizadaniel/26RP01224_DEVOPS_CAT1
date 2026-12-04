import unittest
import os

os.environ["DATABASE_URL"] = "sqlite://"
from app import create_app, db


class InventoryApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
            }
        )
        self.client = self.app.test_client()
        with self.app.app_context():
            db.drop_all()
            db.create_all()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def add_product(self, **overrides):
        payload = {
            "name": "Coffee",
            "price": "4.50",
            "quantity": 10,
            "min_stock": 3,
        }
        payload.update(overrides)
        response = self.client.post("/api/products", json=payload)
        self.assertEqual(response.status_code, 201, response.get_json())
        return response.get_json()

    def test_health_page_and_empty_list(self):
        self.assertEqual(self.client.get("/healthz").get_json(), {"status": "ok"})
        self.assertIn(b"Stock desk", self.client.get("/").data)
        self.assertEqual(self.client.get("/api/products").get_json(), [])

    def test_database_initialization_command(self):
        result = self.app.test_cli_runner().invoke(args=["init-db"])
        self.assertEqual(result.exit_code, 0, result.output)

    def test_create_update_and_low_stock(self):
        product = self.add_product()
        updated = self.client.put(
            f"/api/products/{product['id']}",
            json={"name": "Ground coffee", "quantity": 2},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.get_json()["name"], "Ground coffee")
        self.assertTrue(updated.get_json()["low_stock"])

    def test_invalid_and_duplicate_products(self):
        self.assertEqual(
            self.client.post("/api/products", json={"name": "", "price": 2}).status_code,
            400,
        )
        self.add_product()
        duplicate = self.client.post(
            "/api/products", json={"name": "Coffee", "price": 2}
        )
        self.assertEqual(duplicate.status_code, 409)

    def test_rejects_non_object_json_bodies(self):
        response = self.client.post("/api/products", json=["unexpected"])
        self.assertEqual(response.status_code, 400)
        sale = self.client.post("/api/sales", json=["unexpected"])
        self.assertEqual(sale.status_code, 400)

    def test_sale_reduces_stock_and_updates_report(self):
        product = self.add_product()
        sale = self.client.post(
            "/api/sales",
            json={"product_id": product["id"], "quantity": 4},
        )
        self.assertEqual(sale.status_code, 201)
        self.assertEqual(sale.get_json()["remaining_stock"], 6)
        report = self.client.get("/api/reports/sales").get_json()
        self.assertEqual(report, {"sale_count": 1, "units_sold": 4, "revenue": 18.0})

    def test_rejects_overselling_without_changing_stock(self):
        product = self.add_product(quantity=2)
        sale = self.client.post(
            "/api/sales",
            json={"product_id": product["id"], "quantity": 3},
        )
        self.assertEqual(sale.status_code, 409)
        remaining = self.client.get("/api/products").get_json()[0]["quantity"]
        self.assertEqual(remaining, 2)


if __name__ == "__main__":
    unittest.main()
