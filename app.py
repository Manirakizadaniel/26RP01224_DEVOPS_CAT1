import os
from decimal import Decimal, InvalidOperation
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

db = SQLAlchemy()


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=0)
    min_stock = db.Column(db.Integer, nullable=False, default=5)


class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    created_at = db.Column(
        db.DateTime, nullable=False, server_default=db.func.current_timestamp()
    )
    product = db.relationship(Product)


def _integer(value, field, minimum=0):
    if isinstance(value, bool):
        raise ValueError(f"{field} must be an integer")
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be an integer") from None
    if str(value).strip() != str(parsed) or parsed < minimum:
        raise ValueError(f"{field} must be an integer greater than or equal to {minimum}")
    return parsed


def _price(value):
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("price must be a non-negative number") from None
    if not parsed.is_finite() or parsed < 0 or parsed.as_tuple().exponent < -2:
        raise ValueError("price must be a non-negative amount with at most two decimals")
    return parsed


def _product_json(product):
    return {
        "id": product.id,
        "name": product.name,
        "price": float(product.price),
        "quantity": product.quantity,
        "min_stock": product.min_stock,
        "low_stock": product.quantity <= product.min_stock,
    }


def _json_object():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None
    return data


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///inventory.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    if test_config:
        app.config.update(test_config)
    database_url = app.config["SQLALCHEMY_DATABASE_URI"]
    if database_url.startswith("postgres://"):
        app.config["SQLALCHEMY_DATABASE_URI"] = database_url.replace(
            "postgres://", "postgresql+psycopg://", 1
        )

    db.init_app(app)

    @app.cli.command("init-db")
    def initialize_database():
        db.create_all()
        app.logger.info("Database schema is ready")

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/healthz")
    def health():
        db.session.execute(select(1))
        return jsonify(status="ok")

    @app.get("/api/products")
    def list_products():
        products = db.session.execute(
            select(Product).order_by(Product.name)
        ).scalars()
        return jsonify([_product_json(product) for product in products])

    @app.post("/api/products")
    def create_product():
        data = _json_object()
        if data is None:
            return jsonify(error="request body must be a JSON object"), 400
        try:
            name = data.get("name", "").strip()
            if not name or len(name) > 120:
                raise ValueError("name must contain 1 to 120 characters")
            product = Product(
                name=name,
                price=_price(data.get("price")),
                quantity=_integer(data.get("quantity", 0), "quantity"),
                min_stock=_integer(data.get("min_stock", 5), "min_stock"),
            )
        except ValueError as error:
            return jsonify(error=str(error)), 400

        db.session.add(product)
        try:
            db.session.commit()
        except IntegrityError as error:
            db.session.rollback()
            if "unique" in str(error).lower():
                return jsonify(error="a product with that name already exists"), 409
            raise
        return jsonify(_product_json(product)), 201

    @app.put("/api/products/<int:product_id>")
    def update_product(product_id):
        product = db.get_or_404(Product, product_id)
        data = _json_object()
        if data is None:
            return jsonify(error="request body must be a JSON object"), 400
        try:
            if "name" in data:
                name = data["name"].strip()
                if not name or len(name) > 120:
                    raise ValueError("name must contain 1 to 120 characters")
                product.name = name
            if "price" in data:
                product.price = _price(data["price"])
            if "quantity" in data:
                product.quantity = _integer(data["quantity"], "quantity")
            if "min_stock" in data:
                product.min_stock = _integer(data["min_stock"], "min_stock")
        except (AttributeError, ValueError) as error:
            return jsonify(error=str(error)), 400

        try:
            db.session.commit()
        except IntegrityError as error:
            db.session.rollback()
            if "unique" in str(error).lower():
                return jsonify(error="a product with that name already exists"), 409
            raise
        return jsonify(_product_json(product))

    @app.post("/api/sales")
    def record_sale():
        data = _json_object()
        if data is None:
            return jsonify(error="request body must be a JSON object"), 400
        try:
            product_id = _integer(data.get("product_id"), "product_id", minimum=1)
            quantity = _integer(data.get("quantity"), "quantity", minimum=1)
        except ValueError as error:
            return jsonify(error=str(error)), 400

        product = db.session.execute(
            select(Product).where(Product.id == product_id).with_for_update()
        ).scalar_one_or_none()
        if product is None:
            return jsonify(error="product not found"), 404
        if product.quantity < quantity:
            return jsonify(error="requested quantity exceeds available stock"), 409

        product.quantity -= quantity
        sale = Sale(
            product=product,
            quantity=quantity,
            unit_price=product.price,
        )
        db.session.add(sale)
        db.session.commit()
        return jsonify(
            sale_id=sale.id,
            product_id=product.id,
            quantity=quantity,
            unit_price=float(sale.unit_price),
            remaining_stock=product.quantity,
        ), 201

    @app.get("/api/reports/sales")
    def sales_report():
        totals = db.session.execute(
            select(
                func.count(Sale.id),
                func.coalesce(func.sum(Sale.quantity), 0),
                func.coalesce(func.sum(Sale.quantity * Sale.unit_price), 0),
            )
        ).one()
        return jsonify(
            sale_count=totals[0],
            units_sold=int(totals[1]),
            revenue=float(totals[2]),
        )

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    Path("instance").mkdir(exist_ok=True)
    with app.app_context():
        db.create_all()
    app.run(host="0.0.0.0", port=port)
