import os
import secrets
from decimal import Decimal, InvalidOperation
from functools import wraps
from pathlib import Path

import click
from flask import (
    Flask,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, inspect, select, text, update
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="customer")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime, nullable=False, server_default=db.func.current_timestamp()
    )
    orders = db.relationship("Order", back_populates="customer")


class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=0)
    min_stock = db.Column(db.Integer, nullable=False, default=5)
    category_id = db.Column(db.Integer, db.ForeignKey("category.id"))
    active = db.Column(db.Boolean, nullable=False, default=True)
    category = db.relationship(Category)


class CartItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    user = db.relationship(User)
    product = db.relationship(Product)
    __table_args__ = (
        db.UniqueConstraint("user_id", "product_id", name="uq_cart_user_product"),
    )


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    total = db.Column(db.Numeric(12, 2), nullable=False)
    created_at = db.Column(
        db.DateTime, nullable=False, server_default=db.func.current_timestamp()
    )
    updated_at = db.Column(
        db.DateTime, nullable=False, server_default=db.func.current_timestamp()
    )
    customer = db.relationship(User, back_populates="orders")
    items = db.relationship("OrderItem", cascade="all, delete-orphan", order_by="OrderItem.id")


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    product_name = db.Column(db.String(120), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    product = db.relationship(Product)


class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    order_item_id = db.Column(db.Integer, db.ForeignKey("order_item.id"), unique=True)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    created_at = db.Column(
        db.DateTime, nullable=False, server_default=db.func.current_timestamp()
    )
    product = db.relationship(Product)


class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id"))
    message = db.Column(db.String(240), nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime, nullable=False, server_default=db.func.current_timestamp()
    )
    user = db.relationship(User)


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


def _csrf_token():
    token = session.get("_csrf_token")
    if token is None:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def _migrate_legacy_schema():
    inspector = inspect(db.engine)
    additions = {
        "product": {
            "category_id": "INTEGER REFERENCES category(id)",
            "active": "BOOLEAN NOT NULL DEFAULT TRUE",
        },
        "sale": {
            "order_item_id": "INTEGER REFERENCES order_item(id)",
        },
    }
    for table, columns in additions.items():
        existing = {column["name"] for column in inspector.get_columns(table)}
        for column, definition in columns.items():
            if column not in existing:
                db.session.execute(
                    text(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
                )
    db.session.execute(
        text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_sale_order_item_id "
            "ON sale(order_item_id)"
        )
    )
    db.session.commit()


def _ensure_schema():
    db.create_all()
    _migrate_legacy_schema()


def _current_user():
    return getattr(g, "current_user", None)


def _login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if _current_user() is None:
            return redirect(url_for("login", next=request.full_path))
        return view(*args, **kwargs)

    return wrapped


def _role_required(role):
    def decorate(view):
        @_login_required
        @wraps(view)
        def wrapped(*args, **kwargs):
            if _current_user().role != role:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorate


def _notify(user_id, message, order_id=None):
    db.session.add(
        Notification(user_id=user_id, message=message, order_id=order_id)
    )


def _notify_admins(message, order_id=None):
    admins = db.session.execute(
        select(User.id).where(User.role == "admin", User.is_active.is_(True))
    ).scalars()
    for user_id in admins:
        _notify(user_id, message, order_id)


def _notify_low_stock(product):
    if product.quantity <= product.min_stock:
        _notify_admins(
            f"Low stock: {product.name} has {product.quantity} units "
            f"(threshold {product.min_stock})."
        )


def _product_form_values(data, existing=None):
    name = (data.get("name", existing.name if existing else "") or "").strip()
    if not name or len(name) > 120:
        raise ValueError("Product name must contain 1 to 120 characters")
    category_value = data.get("category_id", existing.category_id if existing else "")
    category_id = _integer(category_value, "category_id", minimum=1) if category_value else None
    if category_id is not None and db.session.get(Category, category_id) is None:
        raise ValueError("Select an existing category")
    return {
        "name": name,
        "price": _price(data.get("price", existing.price if existing else None)),
        "quantity": _integer(data.get("quantity", existing.quantity if existing else 0), "quantity"),
        "min_stock": _integer(data.get("min_stock", existing.min_stock if existing else 5), "min_stock"),
        "category_id": category_id,
    }


def _create_product(data):
    values = _product_form_values(data)
    product = Product(**values)
    db.session.add(product)
    db.session.flush()
    _notify_low_stock(product)
    db.session.commit()
    return product


def _update_product(product, data):
    values = _product_form_values(data, existing=product)
    for field, value in values.items():
        setattr(product, field, value)
    db.session.flush()
    _notify_low_stock(product)
    db.session.commit()


def _update_order_status(order, action):
    if action == "confirm":
        if order.status != "pending":
            raise ValueError("Only pending orders can be confirmed")
        for item in sorted(order.items, key=lambda row: row.product_id):
            result = db.session.execute(
                update(Product)
                .where(Product.id == item.product_id, Product.quantity >= item.quantity)
                .values(quantity=Product.quantity - item.quantity)
                .execution_options(synchronize_session=False)
            )
            if result.rowcount != 1:
                raise ValueError(
                    f"Insufficient stock for {item.product_name}; the order remains pending"
                )
        order.status = "confirmed"
        notice = f"Order #{order.id} was confirmed and stock reserved."
    elif action == "reject":
        if order.status != "pending":
            raise ValueError("Only pending orders can be rejected")
        order.status = "rejected"
        notice = f"Order #{order.id} was rejected."
    elif action == "cancel":
        if order.status not in {"pending", "confirmed"}:
            raise ValueError("Only pending or confirmed orders can be cancelled")
        was_confirmed = order.status == "confirmed"
        if was_confirmed:
            for item in order.items:
                db.session.execute(
                    update(Product)
                    .where(Product.id == item.product_id)
                    .values(quantity=Product.quantity + item.quantity)
                    .execution_options(synchronize_session=False)
                )
        order.status = "cancelled"
        notice = f"Order #{order.id} was cancelled."
    elif action == "complete":
        if order.status != "confirmed":
            raise ValueError("Only confirmed orders can be completed")
        for item in order.items:
            existing_sale = db.session.execute(
                select(Sale.id).where(Sale.order_item_id == item.id)
            ).scalar_one_or_none()
            if existing_sale is None:
                db.session.add(
                    Sale(
                        product_id=item.product_id,
                        order_item_id=item.id,
                        quantity=item.quantity,
                        unit_price=item.unit_price,
                    )
                )
        order.status = "completed"
        notice = f"Order #{order.id} was completed and recorded as a sale."
    else:
        raise ValueError("Unsupported order action")

    from sqlalchemy import func as sql_func

    order.updated_at = sql_func.current_timestamp()
    _notify(order.customer_id, notice, order.id)
    db.session.flush()
    if action == "confirm":
        db.session.expire_all()
        for item in order.items:
            product = db.session.get(Product, item.product_id)
            _notify_low_stock(product)
    db.session.commit()


def _order_or_404(order_id):
    order = db.session.execute(
        select(Order).where(Order.id == order_id).with_for_update()
    ).scalar_one_or_none()
    if order is None:
        abort(404)
    return order


def _visible_order(order_id):
    order = db.get_or_404(Order, order_id)
    user = _current_user()
    if user.role != "admin" and order.customer_id != user.id:
        abort(404)
    return order


def _money(value):
    return f"RWF {Decimal(value):,.2f}"


def _json_object():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///inventory.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "").lower() == "true",
        PERMANENT_SESSION_LIFETIME=60 * 60 * 8,
    )
    if test_config:
        app.config.update(test_config)
    database_url = app.config["SQLALCHEMY_DATABASE_URI"]
    if database_url.startswith("postgres://"):
        app.config["SQLALCHEMY_DATABASE_URI"] = database_url.replace(
            "postgres://", "postgresql+psycopg://", 1
        )

    db.init_app(app)

    @app.before_request
    def load_user_and_check_csrf():
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            expected = session.get("_csrf_token")
            supplied = (
                request.headers.get("X-CSRF-Token")
                or request.form.get("_csrf_token")
            )
            if (
                not expected
                or not supplied
                or not secrets.compare_digest(expected, supplied)
            ):
                if request.is_json:
                    return jsonify(error="CSRF token missing or invalid"), 400
                abort(400, description="CSRF token missing or invalid")

        user_id = session.get("user_id")
        g.current_user = db.session.get(User, user_id) if user_id else None
        if g.current_user is not None and not g.current_user.is_active:
            session.clear()
            g.current_user = None

    @app.context_processor
    def template_context():
        user = _current_user()
        unread = 0
        cart_count = 0
        if user is not None:
            unread = db.session.scalar(
                select(func.count(Notification.id)).where(
                    Notification.user_id == user.id,
                    Notification.is_read.is_(False),
                )
            )
            if user.role == "customer":
                cart_count = db.session.scalar(
                    select(func.coalesce(func.sum(CartItem.quantity), 0)).where(
                        CartItem.user_id == user.id
                    )
                )
        return {
            "current_user": user,
            "csrf_token": _csrf_token,
            "unread_notifications": unread,
            "cart_count": cart_count,
            "money": _money,
        }

    @app.cli.command("init-db")
    def initialize_database():
        _ensure_schema()
        app.logger.info("Database schema is ready")

    @app.cli.command("seed-grocery-demo")
    def seed_grocery_demo():
        """Add the illustrative SmartGrocery catalogue without changing existing data."""
        _ensure_schema()
        category_names = (
            "Grains",
            "Legumes",
            "Cooking essentials",
            "Beverages",
            "Household essentials",
            "Personal care",
        )
        categories = {
            category.name: category
            for category in db.session.execute(
                select(Category).where(Category.name.in_(category_names))
            ).scalars()
        }
        added_categories = 0
        for name in category_names:
            if name not in categories:
                category = Category(name=name)
                db.session.add(category)
                categories[name] = category
                added_categories += 1
        db.session.flush()

        products = (
            ("Rice 5kg", "7500.00", 25, "Grains"),
            ("Rice 1kg", "1600.00", 40, "Grains"),
            ("Beans 2kg", "3000.00", 30, "Legumes"),
            ("Beans 1kg", "1600.00", 40, "Legumes"),
            ("Maize flour 2kg", "1800.00", 35, "Grains"),
            ("Wheat flour 2kg", "2500.00", 30, "Grains"),
            ("Sugar 1kg", "1500.00", 35, "Cooking essentials"),
            ("Cooking oil 1L", "2500.00", 25, "Cooking essentials"),
            ("Salt 1kg", "700.00", 40, "Cooking essentials"),
            ("Milk 1L", "1200.00", 30, "Beverages"),
            ("Bottled water", "500.00", 50, "Beverages"),
            ("Orange juice", "1500.00", 25, "Beverages"),
            ("Laundry detergent", "2500.00", 20, "Household essentials"),
            ("Bathing soap", "800.00", 40, "Household essentials"),
            ("Toothpaste", "1800.00", 25, "Personal care"),
        )
        existing_names = set(
            db.session.execute(
                select(Product.name).where(
                    Product.name.in_([product[0] for product in products])
                )
            ).scalars()
        )
        added_products = 0
        for name, price, quantity, category_name in products:
            if name in existing_names:
                continue
            db.session.add(
                Product(
                    name=name,
                    price=Decimal(price),
                    quantity=quantity,
                    min_stock=5,
                    category_id=categories[category_name].id,
                )
            )
            added_products += 1
        db.session.commit()
        click.echo(
            f"Added {added_categories} categories and {added_products} products."
        )
        click.echo("Prices and opening stock are illustrative demo values.")

    @app.cli.command("create-admin")
    @click.option("--name", prompt=True, help="Administrator display name.")
    @click.option("--email", prompt=True, help="Administrator email address.")
    def create_admin(name, email):
        _ensure_schema()
        name = name.strip()
        email = email.strip().lower()
        if not name or len(name) > 120 or "@" not in email:
            raise click.ClickException("Enter a valid name and email address")
        if db.session.execute(select(User.id).where(User.email == email)).first():
            raise click.ClickException("That email address is already registered")
        password = click.prompt("Password", hide_input=True, confirmation_prompt=True)
        if len(password) < 10:
            raise click.ClickException("Password must contain at least 10 characters")
        db.session.add(
            User(
                name=name,
                email=email,
                password_hash=generate_password_hash(password),
                role="admin",
            )
        )
        db.session.commit()
        click.echo(f"Administrator account created for {email}")

    @app.get("/csrf-token")
    def csrf_token_endpoint():
        return jsonify(csrf_token=_csrf_token())

    @app.get("/healthz")
    def health():
        db.session.execute(select(1))
        return jsonify(status="ok")

    @app.get("/")
    def storefront():
        query = select(Product).where(Product.active.is_(True))
        search = request.args.get("q", "").strip()
        category_id = request.args.get("category", "").strip()
        if search:
            query = query.where(Product.name.ilike(f"%{search}%"))
        selected_category = None
        if category_id:
            try:
                selected_category = _integer(category_id, "category", minimum=1)
            except ValueError:
                abort(400, description="Invalid category filter")
            query = query.where(Product.category_id == selected_category)
        products = db.session.execute(query.order_by(Product.name)).scalars().all()
        categories = db.session.execute(select(Category).order_by(Category.name)).scalars().all()
        return render_template(
            "index.html",
            products=products,
            categories=categories,
            search=search,
            selected_category=selected_category,
        )

    @app.get("/products/<int:product_id>")
    def product_detail(product_id):
        product = db.session.execute(
            select(Product).where(Product.id == product_id, Product.active.is_(True))
        ).scalar_one_or_none()
        if product is None:
            abort(404)
        return render_template("product_detail.html", product=product)

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if _current_user() is not None:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            if not name or len(name) > 120 or "@" not in email:
                flash("Enter a valid name and email address.", "error")
            elif len(password) < 10:
                flash("Password must contain at least 10 characters.", "error")
            elif db.session.execute(select(User.id).where(User.email == email)).first():
                flash("An account with that email already exists.", "error")
            else:
                user = User(
                    name=name,
                    email=email,
                    password_hash=generate_password_hash(password),
                    role="customer",
                )
                db.session.add(user)
                db.session.commit()
                session.clear()
                session["user_id"] = user.id
                flash("Account created. Welcome!", "success")
                return redirect(url_for("dashboard"))
        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if _current_user() is not None:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            user = db.session.execute(select(User).where(User.email == email)).scalar_one_or_none()
            if user is None or not user.is_active or not check_password_hash(
                user.password_hash, password
            ):
                flash("Email or password is incorrect.", "error")
            else:
                next_url = request.form.get("next", "")
                session.clear()
                session["user_id"] = user.id
                flash(f"Welcome back, {user.name}.", "success")
                if next_url.startswith("/") and not next_url.startswith("//"):
                    return redirect(next_url)
                return redirect(url_for("admin_dashboard" if user.role == "admin" else "dashboard"))
        return render_template("login.html", next_url=request.args.get("next", ""))

    @app.post("/logout")
    @_login_required
    def logout():
        session.clear()
        flash("You have been signed out.", "success")
        return redirect(url_for("storefront"))

    @app.get("/dashboard")
    @_role_required("customer")
    def dashboard():
        user = _current_user()
        orders = db.session.execute(
            select(Order).where(Order.customer_id == user.id).order_by(Order.created_at.desc())
        ).scalars().all()
        notifications = db.session.execute(
            select(Notification)
            .where(Notification.user_id == user.id)
            .order_by(Notification.created_at.desc())
            .limit(5)
        ).scalars().all()
        return render_template(
            "dashboard.html", orders=orders, notifications=notifications
        )

    @app.get("/cart")
    @_role_required("customer")
    def cart():
        items = db.session.execute(
            select(CartItem)
            .where(CartItem.user_id == _current_user().id)
            .order_by(CartItem.id)
        ).scalars().all()
        total = sum(
            (item.product.price * item.quantity for item in items), Decimal("0.00")
        )
        return render_template("cart.html", items=items, total=total)

    @app.post("/cart/add/<int:product_id>")
    @_role_required("customer")
    def add_to_cart(product_id):
        product = db.session.execute(
            select(Product).where(Product.id == product_id, Product.active.is_(True))
        ).scalar_one_or_none()
        if product is None:
            abort(404)
        try:
            quantity = _integer(request.form.get("quantity", "1"), "quantity", minimum=1)
            item = db.session.execute(
                select(CartItem).where(
                    CartItem.user_id == _current_user().id,
                    CartItem.product_id == product.id,
                )
            ).scalar_one_or_none()
            new_quantity = quantity + (item.quantity if item else 0)
            if new_quantity > product.quantity:
                raise ValueError("Requested quantity exceeds available stock")
            if item:
                item.quantity = new_quantity
            else:
                db.session.add(
                    CartItem(
                        user_id=_current_user().id,
                        product_id=product.id,
                        quantity=quantity,
                    )
                )
            db.session.commit()
            flash(f"Added {product.name} to your cart.", "success")
        except ValueError as error:
            db.session.rollback()
            flash(str(error), "error")
        return redirect(url_for("storefront"))

    @app.post("/cart/item/<int:item_id>")
    @_role_required("customer")
    def update_cart_item(item_id):
        item = db.session.execute(
            select(CartItem).where(
                CartItem.id == item_id, CartItem.user_id == _current_user().id
            )
        ).scalar_one_or_none()
        if item is None:
            abort(404)
        try:
            quantity = _integer(request.form.get("quantity"), "quantity", minimum=1)
            if quantity > item.product.quantity:
                raise ValueError("Requested quantity exceeds available stock")
            item.quantity = quantity
            db.session.commit()
            flash("Cart quantity updated.", "success")
        except ValueError as error:
            db.session.rollback()
            flash(str(error), "error")
        return redirect(url_for("cart"))

    @app.post("/cart/item/<int:item_id>/remove")
    @_role_required("customer")
    def remove_cart_item(item_id):
        item = db.session.execute(
            select(CartItem).where(
                CartItem.id == item_id, CartItem.user_id == _current_user().id
            )
        ).scalar_one_or_none()
        if item is None:
            abort(404)
        db.session.delete(item)
        db.session.commit()
        flash("Item removed from cart.", "success")
        return redirect(url_for("cart"))

    @app.post("/checkout")
    @_role_required("customer")
    def checkout():
        items = db.session.execute(
            select(CartItem)
            .where(CartItem.user_id == _current_user().id)
            .order_by(CartItem.product_id)
        ).scalars().all()
        if not items:
            flash("Your cart is empty.", "error")
            return redirect(url_for("cart"))
        for item in items:
            if not item.product.active or item.quantity > item.product.quantity:
                flash(
                    f"Stock changed for {item.product.name}. Update your cart before checkout.",
                    "error",
                )
                return redirect(url_for("cart"))

        total = sum(
            (item.product.price * item.quantity for item in items), Decimal("0.00")
        )
        order = Order(
            customer_id=_current_user().id,
            status="pending",
            total=total,
        )
        db.session.add(order)
        db.session.flush()
        for item in items:
            db.session.add(
                OrderItem(
                    order_id=order.id,
                    product_id=item.product_id,
                    product_name=item.product.name,
                    quantity=item.quantity,
                    unit_price=item.product.price,
                )
            )
            db.session.delete(item)
        db.session.flush()
        _notify(order.customer_id, f"Order #{order.id} was submitted and is awaiting review.", order.id)
        _notify_admins(f"New order #{order.id} is awaiting review.", order.id)
        db.session.commit()
        flash(f"Order #{order.id} submitted. No payment was collected.", "success")
        return redirect(url_for("order_detail", order_id=order.id))

    @app.get("/orders")
    @_role_required("customer")
    def customer_orders():
        orders = db.session.execute(
            select(Order)
            .where(Order.customer_id == _current_user().id)
            .order_by(Order.created_at.desc())
        ).scalars().all()
        return render_template("orders.html", orders=orders)

    @app.get("/orders/<int:order_id>")
    @_login_required
    def order_detail(order_id):
        order = _visible_order(order_id)
        return render_template("order_detail.html", order=order)

    @app.post("/orders/<int:order_id>/cancel")
    @_login_required
    def cancel_order(order_id):
        order = _visible_order(order_id)
        if _current_user().role != "admin" and order.customer_id != _current_user().id:
            abort(404)
        try:
            _update_order_status(order, "cancel")
            flash(f"Order #{order.id} cancelled.", "success")
        except ValueError as error:
            db.session.rollback()
            flash(str(error), "error")
        return redirect(url_for("order_detail", order_id=order_id))

    @app.get("/notifications")
    @_login_required
    def notifications():
        rows = db.session.execute(
            select(Notification)
            .where(Notification.user_id == _current_user().id)
            .order_by(Notification.created_at.desc())
        ).scalars().all()
        return render_template("notifications.html", notifications=rows)

    @app.post("/notifications/<int:notification_id>/read")
    @_login_required
    def mark_notification_read(notification_id):
        notification = db.session.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.user_id == _current_user().id,
            )
        ).scalar_one_or_none()
        if notification is None:
            abort(404)
        notification.is_read = True
        db.session.commit()
        return redirect(url_for("notifications"))

    @app.get("/admin")
    @_role_required("admin")
    def admin_dashboard():
        products = db.session.execute(
            select(Product).order_by(Product.active.desc(), Product.name)
        ).scalars().all()
        categories = db.session.execute(select(Category).order_by(Category.name)).scalars().all()
        customers = db.session.execute(
            select(User).where(User.role == "customer").order_by(User.created_at.desc())
        ).scalars().all()
        orders = db.session.execute(
            select(Order).order_by(Order.created_at.desc()).limit(50)
        ).scalars().all()
        low_stock = db.session.execute(
            select(Product).where(
                Product.active.is_(True), Product.quantity <= Product.min_stock
            ).order_by(Product.quantity, Product.name)
        ).scalars().all()
        report = db.session.execute(
            select(
                func.count(Sale.id),
                func.coalesce(func.sum(Sale.quantity), 0),
                func.coalesce(func.sum(Sale.quantity * Sale.unit_price), 0),
            )
        ).one()
        notices = db.session.execute(
            select(Notification)
            .where(Notification.user_id == _current_user().id)
            .order_by(Notification.created_at.desc())
            .limit(8)
        ).scalars().all()
        return render_template(
            "admin.html",
            products=products,
            categories=categories,
            customers=customers,
            orders=orders,
            low_stock=low_stock,
            report={
                "sale_count": report[0],
                "units_sold": int(report[1]),
                "revenue": Decimal(report[2]),
            },
            notifications=notices,
        )

    @app.post("/admin/products")
    @_role_required("admin")
    def admin_create_product():
        try:
            product = _create_product(request.form)
            flash(f"Product {product.name} created.", "success")
        except (ValueError, IntegrityError) as error:
            db.session.rollback()
            flash("Product could not be created: " + _safe_error(error), "error")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/products/<int:product_id>/edit")
    @_role_required("admin")
    def admin_edit_product(product_id):
        product = db.get_or_404(Product, product_id)
        try:
            _update_product(product, request.form)
            flash(f"Product {product.name} updated.", "success")
        except (ValueError, IntegrityError) as error:
            db.session.rollback()
            flash("Product could not be updated: " + _safe_error(error), "error")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/products/<int:product_id>/deactivate")
    @_role_required("admin")
    def admin_deactivate_product(product_id):
        product = db.get_or_404(Product, product_id)
        product.active = not product.active
        db.session.commit()
        flash(
            f"Product {product.name} {'activated' if product.active else 'deactivated'}.",
            "success",
        )
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/products/<int:product_id>/stock")
    @_role_required("admin")
    def admin_adjust_stock(product_id):
        product = db.get_or_404(Product, product_id)
        try:
            delta = _integer(request.form.get("delta"), "stock adjustment")
            if delta == 0:
                raise ValueError("Stock adjustment must not be zero")
            if product.quantity + delta < 0:
                raise ValueError("Stock cannot be adjusted below zero")
            product.quantity += delta
            db.session.flush()
            _notify_low_stock(product)
            db.session.commit()
            flash(f"Stock for {product.name} updated to {product.quantity}.", "success")
        except ValueError as error:
            db.session.rollback()
            flash(str(error), "error")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/categories")
    @_role_required("admin")
    def admin_create_category():
        name = request.form.get("name", "").strip()
        if not name or len(name) > 80:
            flash("Category name must contain 1 to 80 characters.", "error")
        else:
            try:
                db.session.add(Category(name=name))
                db.session.commit()
                flash(f"Category {name} created.", "success")
            except IntegrityError:
                db.session.rollback()
                flash("That category already exists.", "error")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/categories/<int:category_id>/edit")
    @_role_required("admin")
    def admin_edit_category(category_id):
        category = db.get_or_404(Category, category_id)
        name = request.form.get("name", "").strip()
        if not name or len(name) > 80:
            flash("Category name must contain 1 to 80 characters.", "error")
        else:
            category.name = name
            try:
                db.session.commit()
                flash("Category updated.", "success")
            except IntegrityError:
                db.session.rollback()
                flash("That category name already exists.", "error")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/categories/<int:category_id>/delete")
    @_role_required("admin")
    def admin_delete_category(category_id):
        category = db.get_or_404(Category, category_id)
        if db.session.execute(
            select(Product.id).where(Product.category_id == category.id).limit(1)
        ).first():
            flash("Move products to another category before deleting this category.", "error")
        else:
            db.session.delete(category)
            db.session.commit()
            flash("Category deleted.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/customers/<int:user_id>/toggle")
    @_role_required("admin")
    def admin_toggle_customer(user_id):
        customer = db.get_or_404(User, user_id)
        if customer.role != "customer":
            abort(404)
        customer.is_active = not customer.is_active
        db.session.commit()
        flash(
            f"Customer {customer.email} {'activated' if customer.is_active else 'deactivated'}.",
            "success",
        )
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/orders/<int:order_id>/transition")
    @_role_required("admin")
    def admin_transition_order(order_id):
        order = _order_or_404(order_id)
        action = request.form.get("action", "")
        try:
            _update_order_status(order, action)
            flash(f"Order #{order.id} updated.", "success")
        except ValueError as error:
            db.session.rollback()
            flash(str(error), "error")
        except IntegrityError:
            db.session.rollback()
            flash("Order could not be updated due to a conflicting transaction.", "error")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/sales")
    @_role_required("admin")
    def admin_direct_sale():
        data = request.form
        try:
            product_id = _integer(data.get("product_id"), "product_id", minimum=1)
            quantity = _integer(data.get("quantity"), "quantity", minimum=1)
        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for("admin_dashboard"))
        result = db.session.execute(
            update(Product)
            .where(
                Product.id == product_id,
                Product.active.is_(True),
                Product.quantity >= quantity,
            )
            .values(quantity=Product.quantity - quantity)
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            db.session.rollback()
            flash("Product is unavailable or requested quantity exceeds stock.", "error")
            return redirect(url_for("admin_dashboard"))
        product = db.session.get(Product, product_id)
        db.session.expire(product, ["quantity"])
        db.session.refresh(product)
        db.session.add(
            Sale(product_id=product.id, quantity=quantity, unit_price=product.price)
        )
        _notify_low_stock(product)
        db.session.commit()
        flash("Sale recorded; stock updated.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.get("/api/products")
    def list_products():
        query = select(Product).where(Product.active.is_(True))
        search = request.args.get("q", "").strip()
        if search:
            query = query.where(Product.name.ilike(f"%{search}%"))
        products = db.session.execute(query.order_by(Product.name)).scalars()
        return jsonify(
            [
                {
                    "id": product.id,
                    "name": product.name,
                    "price": float(product.price),
                    "quantity": product.quantity,
                    "min_stock": product.min_stock,
                    "low_stock": product.quantity <= product.min_stock,
                    "category": product.category.name if product.category else None,
                }
                for product in products
            ]
        )

    @app.post("/api/products")
    @_role_required("admin")
    def create_product_api():
        data = _json_object()
        if data is None:
            return jsonify(error="request body must be a JSON object"), 400
        try:
            product = _create_product(data)
        except ValueError as error:
            db.session.rollback()
            return jsonify(error=str(error)), 400
        except IntegrityError:
            db.session.rollback()
            return jsonify(error="a product with that name already exists"), 409
        return jsonify(_product_json(product)), 201

    @app.put("/api/products/<int:product_id>")
    @_role_required("admin")
    def update_product_api(product_id):
        product = db.get_or_404(Product, product_id)
        data = _json_object()
        if data is None:
            return jsonify(error="request body must be a JSON object"), 400
        try:
            _update_product(product, data)
        except ValueError as error:
            db.session.rollback()
            return jsonify(error=str(error)), 400
        except IntegrityError:
            db.session.rollback()
            return jsonify(error="a product with that name already exists"), 409
        return jsonify(_product_json(product))

    @app.post("/api/sales")
    @_role_required("admin")
    def record_sale_api():
        data = _json_object()
        if data is None:
            return jsonify(error="request body must be a JSON object"), 400
        try:
            product_id = _integer(data.get("product_id"), "product_id", minimum=1)
            quantity = _integer(data.get("quantity"), "quantity", minimum=1)
        except ValueError as error:
            return jsonify(error=str(error)), 400
        result = db.session.execute(
            update(Product)
            .where(
                Product.id == product_id,
                Product.active.is_(True),
                Product.quantity >= quantity,
            )
            .values(quantity=Product.quantity - quantity)
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            db.session.rollback()
            product = db.session.get(Product, product_id)
            if product is None:
                return jsonify(error="product not found"), 404
            return jsonify(error="requested quantity exceeds available stock"), 409
        product = db.session.get(Product, product_id)
        db.session.expire(product, ["quantity"])
        db.session.refresh(product)
        sale = Sale(product_id=product.id, quantity=quantity, unit_price=product.price)
        db.session.add(sale)
        _notify_low_stock(product)
        db.session.commit()
        return jsonify(
            sale_id=sale.id,
            product_id=product.id,
            quantity=quantity,
            unit_price=float(sale.unit_price),
            remaining_stock=product.quantity,
        ), 201

    @app.get("/api/reports/sales")
    @_role_required("admin")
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

    @app.template_filter("currency")
    def currency(value):
        return _money(value)

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    def handle_http_error(error):
        if request.is_json:
            return jsonify(error=error.description), error.code
        return render_template("error.html", error=error), error.code

    return app


def _product_json(product):
    return {
        "id": product.id,
        "name": product.name,
        "price": float(product.price),
        "quantity": product.quantity,
        "min_stock": product.min_stock,
        "low_stock": product.quantity <= product.min_stock,
        "category": product.category.name if product.category else None,
    }


def _safe_error(error):
    if isinstance(error, IntegrityError):
        return "a product with that name or category already exists"
    return str(error)


app = create_app()

if __name__ == "__main__":
    Path("instance").mkdir(exist_ok=True)
    with app.app_context():
        _ensure_schema()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
