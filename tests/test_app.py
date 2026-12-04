import os
import tempfile
import unittest
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite://"
from sqlalchemy import inspect, text
from werkzeug.security import generate_password_hash

from app import (
    CartItem,
    Category,
    Notification,
    Order,
    Product,
    Sale,
    User,
    _migrate_legacy_schema,
    create_app,
    db,
)


class CommerceWorkflowTests(unittest.TestCase):
    ADMIN_EMAIL = "owner@example.test"
    CUSTOMER_EMAIL = "shopper@example.test"
    PASSWORD = "correct-horse-battery"

    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-key-not-for-production",
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
                "SESSION_COOKIE_SECURE": False,
            }
        )
        self.client = self.app.test_client()
        with self.app.app_context():
            db.create_all()
            db.session.add_all(
                [
                    User(
                        name="Store Owner",
                        email=self.ADMIN_EMAIL,
                        password_hash=generate_password_hash(self.PASSWORD),
                        role="admin",
                    ),
                    User(
                        name="Customer One",
                        email=self.CUSTOMER_EMAIL,
                        password_hash=generate_password_hash(self.PASSWORD),
                        role="customer",
                    ),
                    User(
                        name="Customer Two",
                        email="second@example.test",
                        password_hash=generate_password_hash(self.PASSWORD),
                        role="customer",
                    ),
                ]
            )
            db.session.commit()
        self.login(self.ADMIN_EMAIL)

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def csrf(self):
        response = self.client.get("/csrf-token")
        self.assertEqual(response.status_code, 200)
        return response.get_json()["csrf_token"]

    def post_form(self, path, data=None, follow_redirects=False):
        payload = dict(data or {})
        payload["_csrf_token"] = self.csrf()
        return self.client.post(path, data=payload, follow_redirects=follow_redirects)

    def post_json(self, path, data, expected=None):
        response = self.client.post(
            path,
            json=data,
            headers={"X-CSRF-Token": self.csrf()},
        )
        if expected is not None:
            self.assertEqual(response.status_code, expected, response.get_json())
        return response

    def put_json(self, path, data, expected=None):
        response = self.client.put(
            path,
            json=data,
            headers={"X-CSRF-Token": self.csrf()},
        )
        if expected is not None:
            self.assertEqual(response.status_code, expected, response.get_json())
        return response

    def login(self, email, password=None):
        if self.client.get("/dashboard").status_code != 302 and self.client.get("/admin").status_code != 302:
            self.post_form("/logout")
        response = self.post_form(
            "/login",
            {"email": email, "password": password or self.PASSWORD},
        )
        self.assertEqual(response.status_code, 302)
        return response

    def add_product(self, **overrides):
        payload = {
            "name": "Coffee",
            "price": "4.50",
            "quantity": 10,
            "min_stock": 3,
        }
        payload.update(overrides)
        response = self.post_json("/api/products", payload, expected=201)
        return response.get_json()

    def create_customer_order(self, product_id, quantity):
        self.login(self.CUSTOMER_EMAIL)
        response = self.post_form(
            f"/cart/add/{product_id}", {"quantity": str(quantity)}
        )
        self.assertEqual(response.status_code, 302)
        response = self.post_form("/checkout")
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            return db.session.scalar(
                db.select(Order).order_by(Order.id.desc())
            ).id

    def test_public_store_health_search_and_product_details(self):
        self.add_product()
        self.assertEqual(self.client.get("/healthz").get_json(), {"status": "ok"})
        store = self.client.get("/")
        self.assertEqual(store.status_code, 200)
        self.assertIn(b"Fresh Choices. Smart Shopping.", store.data)
        self.assertIn(b"SmartGrocery", store.data)
        self.assertIn(b"illustrative examples", store.data)
        self.assertIn(b"Explore categories", store.data)
        self.assertIn(b"RWF 4.50", store.data)
        self.assertIn(b"class=\"site-footer\"", store.data)
        self.assertIn(b"No payments are collected", store.data)
        self.assertIn(b"Coffee", self.client.get("/?q=off").data)
        self.assertNotIn(b"Coffee", self.client.get("/?q=tea").data)
        self.assertEqual(self.client.get("/products/1").status_code, 200)

    def test_csrf_required_for_state_changes(self):
        response = self.client.post(
            "/api/products", json={"name": "Tea", "price": 1}
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("CSRF", response.get_json()["error"])

    def test_product_create_update_duplicate_and_validation(self):
        product = self.add_product()
        updated = self.put_json(
            f"/api/products/{product['id']}",
            {"name": "Ground coffee", "quantity": 2},
            expected=200,
        ).get_json()
        self.assertEqual(updated["name"], "Ground coffee")
        self.assertTrue(updated["low_stock"])
        duplicate = self.post_json(
            "/api/products",
            {"name": "Ground coffee", "price": 2},
            expected=409,
        )
        self.assertIn("already exists", duplicate.get_json()["error"])
        invalid = self.post_json(
            "/api/products", {"name": "", "price": 2}, expected=400
        )
        self.assertIn("name", invalid.get_json()["error"])

    def test_category_create_edit_filter_and_delete_rules(self):
        self.post_form("/admin/categories", {"name": "Beverages"})
        with self.app.app_context():
            category = db.session.scalar(db.select(Category))
            category_id = category.id
        self.add_product(category_id=str(category_id))
        self.assertIn(
            b"Beverages",
            self.client.get(f"/?category={category_id}").data,
        )
        response = self.post_form(
            f"/admin/categories/{category_id}/edit", {"name": "Drinks"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn(b"Drinks", self.client.get("/").data)
        self.post_form(f"/admin/categories/{category_id}/delete")
        with self.app.app_context():
            self.assertIsNotNone(db.session.get(Category, category_id))
        self.post_form(
            f"/admin/products/1/edit",
            {
                "name": "Coffee",
                "price": "4.50",
                "quantity": "10",
                "min_stock": "3",
                "category_id": "",
            },
        )
        self.post_form(f"/admin/categories/{category_id}/delete")
        with self.app.app_context():
            self.assertIsNone(db.session.get(Category, category_id))

    def test_customer_registration_login_invalid_login_and_logout(self):
        self.post_form("/logout")
        response = self.post_form(
            "/register",
            {
                "name": "New Shopper",
                "email": "new@example.test",
                "password": "long-enough-password",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/dashboard").status_code, 200)
        self.post_form("/logout")
        response = self.post_form(
            "/login",
            {"email": "new@example.test", "password": "wrong-password"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"incorrect", response.data)
        response = self.post_form(
            "/login",
            {"email": "new@example.test", "password": "long-enough-password"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/dashboard").status_code, 200)
        self.post_form("/logout")
        self.assertEqual(self.client.get("/dashboard").status_code, 302)

    def test_admin_login_valid_invalid_and_admin_dashboard(self):
        self.post_form("/logout")
        invalid = self.post_form(
            "/login", {"email": self.ADMIN_EMAIL, "password": "wrong"}
        )
        self.assertEqual(invalid.status_code, 200)
        self.assertIn(b"incorrect", invalid.data)
        valid = self.post_form(
            "/login", {"email": self.ADMIN_EMAIL, "password": self.PASSWORD}
        )
        self.assertEqual(valid.status_code, 302)
        dashboard = self.client.get("/admin")
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn(b"admin-sidebar", dashboard.data)
        self.assertIn(b"Sales &amp; reports", dashboard.data)

    def test_registration_rejects_short_password_and_duplicate_email(self):
        self.post_form("/logout")
        response = self.post_form(
            "/register",
            {"name": "Bad", "email": "bad@example.test", "password": "short"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"at least 10 characters", response.data)
        response = self.post_form(
            "/register",
            {
                "name": "Duplicate",
                "email": self.CUSTOMER_EMAIL,
                "password": self.PASSWORD,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"already exists", response.data)

    def test_admin_initial_account_cli(self):
        result = self.app.test_cli_runner().invoke(
            args=[
                "create-admin",
                "--name",
                "New Admin",
                "--email",
                "new-admin@example.test",
            ],
            input="administrator-password\nadministrator-password\n",
        )
        self.assertEqual(result.exit_code, 0, result.output)
        with self.app.app_context():
            user = db.session.scalar(
                db.select(User).where(User.email == "new-admin@example.test")
            )
            self.assertEqual(user.role, "admin")
            self.assertNotEqual(user.password_hash, "administrator-password")

    def test_admin_only_pages_and_mutations_reject_customers(self):
        product = self.add_product()
        self.login(self.CUSTOMER_EMAIL)
        self.assertEqual(self.client.get("/admin").status_code, 403)
        response = self.post_json(
            "/api/products",
            {"name": "Unauthorized", "price": 1},
            expected=403,
        )
        self.assertIn("permission", response.get_json()["error"])
        self.assertEqual(self.client.get("/api/reports/sales").status_code, 403)
        self.assertIsNotNone(product)

    def test_cart_totals_updates_removal_and_stock_validation(self):
        first = self.add_product(name="Coffee", price="4.50", quantity=8)
        second = self.add_product(name="Tea", price="2.25", quantity=5)
        self.login(self.CUSTOMER_EMAIL)
        self.post_form(f"/cart/add/{first['id']}", {"quantity": "2"})
        self.post_form(f"/cart/add/{second['id']}", {"quantity": "2"})
        cart_page = self.client.get("/cart")
        self.assertIn(b"RWF 13.50", cart_page.data)
        with self.app.app_context():
            item = db.session.scalar(
                db.select(CartItem).where(CartItem.product_id == first["id"])
            )
            item_id = item.id
        self.post_form(f"/cart/item/{item_id}", {"quantity": "3"})
        self.assertIn(b"RWF 18.00", self.client.get("/cart").data)
        self.post_form(f"/cart/item/{item_id}/remove")
        self.assertNotIn(b"Coffee", self.client.get("/cart").data)
        self.post_form(f"/cart/add/{second['id']}", {"quantity": "99"})
        self.assertIn(b"exceeds available stock", self.client.get("/cart").data)

    def test_checkout_creates_pending_order_without_reducing_stock(self):
        product = self.add_product()
        order_id = self.create_customer_order(product["id"], 4)
        with self.app.app_context():
            order = db.session.get(Order, order_id)
            self.assertEqual(order.status, "pending")
            self.assertEqual(str(order.total), "18.00")
            self.assertEqual(order.items[0].product_name, "Coffee")
            self.assertEqual(db.session.get(Product, product["id"]).quantity, 10)
            self.assertEqual(
                db.session.scalar(db.select(db.func.count(CartItem.id))), 0
            )
            admin = db.session.scalar(
                db.select(User).where(User.email == self.ADMIN_EMAIL)
            )
            self.assertGreater(
                db.session.scalar(
                    db.select(db.func.count(Notification.id)).where(
                        Notification.user_id == admin.id
                    )
                ),
                0,
            )

    def test_order_confirm_deducts_stock_and_emits_customer_notification(self):
        product = self.add_product()
        order_id = self.create_customer_order(product["id"], 4)
        self.login(self.ADMIN_EMAIL)
        response = self.post_form(
            f"/admin/orders/{order_id}/transition", {"action": "confirm"}
        )
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            order = db.session.get(Order, order_id)
            self.assertEqual(order.status, "confirmed")
            self.assertEqual(db.session.get(Product, product["id"]).quantity, 6)
            customer = db.session.scalar(
                db.select(User).where(User.email == self.CUSTOMER_EMAIL)
            )
            self.assertGreater(
                db.session.scalar(
                    db.select(db.func.count(Notification.id)).where(
                        Notification.user_id == customer.id
                    )
                ),
                0,
            )

    def test_repeated_confirmation_never_deducts_stock_twice(self):
        product = self.add_product()
        order_id = self.create_customer_order(product["id"], 4)
        self.login(self.ADMIN_EMAIL)
        self.post_form(
            f"/admin/orders/{order_id}/transition", {"action": "confirm"}
        )
        self.post_form(
            f"/admin/orders/{order_id}/transition", {"action": "confirm"}
        )
        with self.app.app_context():
            self.assertEqual(db.session.get(Product, product["id"]).quantity, 6)
            self.assertEqual(db.session.get(Order, order_id).status, "confirmed")

    def test_rejected_order_does_not_change_stock(self):
        product = self.add_product()
        order_id = self.create_customer_order(product["id"], 3)
        self.login(self.ADMIN_EMAIL)
        self.post_form(
            f"/admin/orders/{order_id}/transition", {"action": "reject"}
        )
        with self.app.app_context():
            self.assertEqual(db.session.get(Product, product["id"]).quantity, 10)
            self.assertEqual(db.session.get(Order, order_id).status, "rejected")

    def test_competing_orders_only_reserve_available_stock(self):
        product = self.add_product(quantity=5)
        first_order = self.create_customer_order(product["id"], 4)
        second_order = self.create_customer_order(product["id"], 4)
        self.login(self.ADMIN_EMAIL)
        self.post_form(
            f"/admin/orders/{first_order}/transition", {"action": "confirm"}
        )
        response = self.post_form(
            f"/admin/orders/{second_order}/transition", {"action": "confirm"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn(b"Insufficient stock", self.client.get("/admin").data)
        with self.app.app_context():
            self.assertEqual(db.session.get(Product, product["id"]).quantity, 1)
            self.assertEqual(db.session.get(Order, first_order).status, "confirmed")
            self.assertEqual(db.session.get(Order, second_order).status, "pending")

    def test_confirmed_cancellation_restores_stock_exactly_once(self):
        product = self.add_product()
        order_id = self.create_customer_order(product["id"], 4)
        self.login(self.ADMIN_EMAIL)
        self.post_form(
            f"/admin/orders/{order_id}/transition", {"action": "confirm"}
        )
        self.login(self.CUSTOMER_EMAIL)
        self.post_form(f"/orders/{order_id}/cancel")
        self.post_form(f"/orders/{order_id}/cancel")
        with self.app.app_context():
            self.assertEqual(db.session.get(Product, product["id"]).quantity, 10)
            self.assertEqual(db.session.get(Order, order_id).status, "cancelled")

    def test_admin_cancellation_of_confirmed_order_restores_reserved_stock(self):
        product = self.add_product()
        order_id = self.create_customer_order(product["id"], 4)
        self.login(self.ADMIN_EMAIL)
        self.post_form(
            f"/admin/orders/{order_id}/transition", {"action": "confirm"}
        )
        self.post_form(
            f"/admin/orders/{order_id}/transition", {"action": "cancel"}
        )
        with self.app.app_context():
            self.assertEqual(db.session.get(Product, product["id"]).quantity, 10)
            self.assertEqual(db.session.get(Order, order_id).status, "cancelled")

    def test_pending_order_cancellation_does_not_change_stock(self):
        product = self.add_product()
        order_id = self.create_customer_order(product["id"], 4)
        self.post_form(f"/orders/{order_id}/cancel")
        with self.app.app_context():
            self.assertEqual(db.session.get(Product, product["id"]).quantity, 10)
            self.assertEqual(db.session.get(Order, order_id).status, "cancelled")

    def test_completed_order_creates_sales_once_without_second_stock_change(self):
        product = self.add_product()
        order_id = self.create_customer_order(product["id"], 4)
        self.login(self.ADMIN_EMAIL)
        self.post_form(
            f"/admin/orders/{order_id}/transition", {"action": "confirm"}
        )
        self.post_form(
            f"/admin/orders/{order_id}/transition", {"action": "complete"}
        )
        self.post_form(
            f"/admin/orders/{order_id}/transition", {"action": "complete"}
        )
        with self.app.app_context():
            self.assertEqual(db.session.get(Product, product["id"]).quantity, 6)
            self.assertEqual(db.session.get(Order, order_id).status, "completed")
            self.assertEqual(
                db.session.scalar(db.select(db.func.count(Sale.id))), 1
            )
            result = self.client.get("/api/reports/sales")
            self.assertEqual(
                result.get_json(),
                {"sale_count": 1, "units_sold": 4, "revenue": 18.0},
            )

    def test_customers_cannot_view_another_customers_order_or_notifications(self):
        product = self.add_product()
        order_id = self.create_customer_order(product["id"], 1)
        self.login("second@example.test")
        self.assertEqual(self.client.get(f"/orders/{order_id}").status_code, 404)
        history = self.client.get("/orders")
        self.assertNotIn(f"Order #{order_id}".encode(), history.data)
        self.post_form(f"/orders/{order_id}/cancel")
        with self.app.app_context():
            self.assertEqual(db.session.get(Order, order_id).status, "pending")

    def test_customer_can_track_their_own_order(self):
        product = self.add_product()
        order_id = self.create_customer_order(product["id"], 1)
        self.login(self.CUSTOMER_EMAIL)
        response = self.client.get(f"/orders/{order_id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"pending", response.data)
        self.assertIn(b"Coffee", response.data)

    def test_low_stock_threshold_at_below_and_above(self):
        product = self.add_product(quantity=10, min_stock=3)
        self.assertFalse(product["low_stock"])
        at_threshold = self.put_json(
            f"/api/products/{product['id']}",
            {"quantity": 3},
            expected=200,
        ).get_json()
        self.assertTrue(at_threshold["low_stock"])
        below_threshold = self.put_json(
            f"/api/products/{product['id']}",
            {"quantity": 2},
            expected=200,
        ).get_json()
        self.assertTrue(below_threshold["low_stock"])
        self.assertIn(b"Low stock", self.client.get("/admin").data)

    def test_customer_management_deactivates_account(self):
        with self.app.app_context():
            customer = db.session.scalar(
                db.select(User).where(User.email == self.CUSTOMER_EMAIL)
            )
            customer_id = customer.id
        self.post_form(f"/admin/customers/{customer_id}/toggle")
        self.post_form("/logout")
        response = self.post_form(
            "/login", {"email": self.CUSTOMER_EMAIL, "password": self.PASSWORD}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/dashboard").status_code, 302)

    def test_notifications_can_be_marked_read_and_are_user_scoped(self):
        product = self.add_product()
        order_id = self.create_customer_order(product["id"], 1)
        self.login(self.CUSTOMER_EMAIL)
        page = self.client.get("/notifications")
        self.assertIn(f"Order #{order_id}".encode(), page.data)
        with self.app.app_context():
            notice = db.session.scalar(
                db.select(Notification).where(
                    Notification.user_id
                    == db.session.scalar(
                        db.select(User.id).where(User.email == self.CUSTOMER_EMAIL)
                    )
                )
            )
            notice_id = notice.id
        self.post_form(f"/notifications/{notice_id}/read")
        with self.app.app_context():
            self.assertTrue(db.session.get(Notification, notice_id).is_read)

    def test_admin_direct_sale_updates_stock_and_report(self):
        product = self.add_product()
        response = self.post_json(
            "/api/sales",
            {"product_id": product["id"], "quantity": 4},
            expected=201,
        )
        self.assertEqual(response.get_json()["remaining_stock"], 6)
        report = self.client.get("/api/reports/sales").get_json()
        self.assertEqual(
            report, {"sale_count": 1, "units_sold": 4, "revenue": 18.0}
        )
        oversell = self.post_json(
            "/api/sales",
            {"product_id": product["id"], "quantity": 7},
            expected=409,
        )
        self.assertIn("exceeds", oversell.get_json()["error"])

    def test_product_deactivation_removes_it_from_customer_browse(self):
        product = self.add_product()
        self.post_form(f"/admin/products/{product['id']}/deactivate")
        self.assertNotIn(
            f'href="/products/{product["id"]}">Coffee'.encode(),
            self.client.get("/").data,
        )
        self.assertEqual(
            self.client.get(f"/products/{product['id']}").status_code, 404
        )
        self.post_form(f"/admin/products/{product['id']}/deactivate")
        self.assertIn(b"Coffee", self.client.get("/").data)

    def test_grocery_demo_seed_is_repeat_safe_and_preserves_existing_products(self):
        grocery_names = {
            "Rice 5kg",
            "Rice 1kg",
            "Beans 2kg",
            "Beans 1kg",
            "Maize flour 2kg",
            "Wheat flour 2kg",
            "Sugar 1kg",
            "Cooking oil 1L",
            "Salt 1kg",
            "Milk 1L",
            "Bottled water",
            "Orange juice",
            "Laundry detergent",
            "Bathing soap",
            "Toothpaste",
        }
        with self.app.app_context():
            coffee = Product(
                name="K8s test coffee",
                price=4.50,
                quantity=6,
                min_stock=2,
            )
            existing_rice = Product(
                name="Rice 5kg",
                price=1234,
                quantity=7,
                min_stock=1,
            )
            db.session.add_all([coffee, existing_rice])
            db.session.commit()
            coffee_id = coffee.id
            rice_id = existing_rice.id

        runner = self.app.test_cli_runner()
        first_run = runner.invoke(args=["seed-grocery-demo"])
        self.assertEqual(first_run.exit_code, 0, first_run.output)
        self.assertIn("Added 6 categories and 14 products.", first_run.output)
        self.assertIn("illustrative demo values", first_run.output)

        with self.app.app_context():
            self.assertEqual(db.session.get(Product, coffee_id).quantity, 6)
            preserved_rice = db.session.get(Product, rice_id)
            self.assertEqual(preserved_rice.price, 1234)
            self.assertEqual(preserved_rice.quantity, 7)
            self.assertTrue(
                grocery_names.issubset(
                    set(
                        db.session.execute(
                            db.select(Product.name).where(
                                Product.name.in_(grocery_names)
                            )
                        ).scalars()
                    )
                )
            )
            self.assertEqual(db.session.scalar(db.select(db.func.count(Category.id))), 6)
            self.assertEqual(db.session.scalar(db.select(db.func.count(Product.id))), 16)
            self.assertEqual(
                db.session.scalar(
                    db.select(db.func.count(Product.id)).where(
                        Product.category_id.is_not(None)
                    )
                ),
                14,
            )

        second_run = runner.invoke(args=["seed-grocery-demo"])
        self.assertEqual(second_run.exit_code, 0, second_run.output)
        self.assertIn("Added 0 categories and 0 products.", second_run.output)
        with self.app.app_context():
            self.assertEqual(db.session.scalar(db.select(db.func.count(Category.id))), 6)
            self.assertEqual(db.session.scalar(db.select(db.func.count(Product.id))), 16)

    def test_init_db_and_legacy_schema_migration(self):
        result = self.app.test_cli_runner().invoke(args=["init-db"])
        self.assertEqual(result.exit_code, 0, result.output)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "legacy.sqlite"
            legacy_app = create_app(
                {
                    "TESTING": True,
                    "SECRET_KEY": "migration-test",
                    "SQLALCHEMY_DATABASE_URI": f"sqlite:///{path}",
                }
            )
            with legacy_app.app_context():
                db.session.execute(text("CREATE TABLE category (id INTEGER PRIMARY KEY)"))
                db.session.execute(
                    text(
                        "CREATE TABLE product (id INTEGER PRIMARY KEY, name TEXT NOT NULL, "
                        "price NUMERIC NOT NULL, quantity INTEGER NOT NULL, min_stock INTEGER NOT NULL)"
                    )
                )
                db.session.execute(
                    text(
                        "CREATE TABLE order_item (id INTEGER PRIMARY KEY)"
                    )
                )
                db.session.execute(
                    text(
                        "CREATE TABLE sale (id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL, "
                        "quantity INTEGER NOT NULL, unit_price NUMERIC NOT NULL, created_at DATETIME)"
                    )
                )
                db.session.commit()
                _migrate_legacy_schema()
                product_columns = {
                    item["name"] for item in inspect(db.engine).get_columns("product")
                }
                sale_columns = {
                    item["name"] for item in inspect(db.engine).get_columns("sale")
                }
                self.assertIn("active", product_columns)
                self.assertIn("category_id", product_columns)
                self.assertIn("order_item_id", sale_columns)


if __name__ == "__main__":
    unittest.main()
