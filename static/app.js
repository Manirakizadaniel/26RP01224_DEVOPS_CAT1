const money = (value) => new Intl.NumberFormat(undefined, {
  style: "currency",
  currency: "USD",
}).format(value);

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: { "Content-Type": "application/json", ...options.headers },
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || `Request failed (${response.status})`);
  return result;
}

function message(text, isError = false) {
  const element = document.querySelector("#message");
  element.textContent = text;
  element.className = isError ? "error" : "success";
}

async function refresh() {
  const [products, report] = await Promise.all([
    requestJson("/api/products"),
    requestJson("/api/reports/sales"),
  ]);
  const body = document.querySelector("#products");
  const selector = document.querySelector("#sale-product");
  body.replaceChildren();
  selector.replaceChildren();

  if (!products.length) {
    body.innerHTML = '<tr><td colspan="5">No products yet. Add one below.</td></tr>';
  }
  for (const product of products) {
    const row = document.createElement("tr");
    row.innerHTML = `<td>${escapeHtml(product.name)}</td>
      <td>${money(product.price)}</td>
      <td><span class="${product.low_stock ? "stock low" : "stock"}">${product.quantity}</span></td>
      <td>${product.min_stock}</td><td><button class="small" data-product="${product.id}">Edit</button></td>`;
    body.append(row);
    const option = document.createElement("option");
    option.value = product.id;
    option.textContent = `${product.name} (${product.quantity} in stock)`;
    selector.append(option);
  }

  document.querySelector("#sale-count").textContent = report.sale_count;
  document.querySelector("#units-sold").textContent = report.units_sold;
  document.querySelector("#revenue").textContent = money(report.revenue);
}

function escapeHtml(value) {
  return value.replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

document.querySelector("#product-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.currentTarget));
  data.price = Number(data.price);
  data.quantity = Number(data.quantity);
  data.min_stock = Number(data.min_stock);
  try {
    await requestJson("/api/products", { method: "POST", body: JSON.stringify(data) });
    event.currentTarget.reset();
    event.currentTarget.elements.quantity.value = 0;
    event.currentTarget.elements.min_stock.value = 5;
    message("Product added.");
    await refresh();
  } catch (error) {
    message(error.message, true);
  }
});

document.querySelector("#sale-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.currentTarget));
  data.product_id = Number(data.product_id);
  data.quantity = Number(data.quantity);
  try {
    await requestJson("/api/sales", { method: "POST", body: JSON.stringify(data) });
    message("Sale recorded and stock updated.");
    await refresh();
  } catch (error) {
    message(error.message, true);
  }
});

document.querySelector("#products").addEventListener("click", async (event) => {
  const id = event.target.dataset.product;
  if (!id) return;
  const products = await requestJson("/api/products");
  const product = products.find((item) => item.id === Number(id));
  const name = window.prompt("Product name", product.name);
  if (name === null) return;
  const price = window.prompt("Unit price", product.price);
  if (price === null) return;
  const quantity = window.prompt("Quantity on hand", product.quantity);
  if (quantity === null) return;
  const min_stock = window.prompt("Low-stock threshold", product.min_stock);
  if (min_stock === null) return;
  try {
    await requestJson(`/api/products/${id}`, {
      method: "PUT",
      body: JSON.stringify({ name, price: Number(price), quantity: Number(quantity), min_stock: Number(min_stock) }),
    });
    message("Product updated.");
    await refresh();
  } catch (error) {
    message(error.message, true);
  }
});

document.querySelector("#refresh").addEventListener("click", () => refresh().catch((error) => message(error.message, true)));

requestJson("/healthz")
  .then(() => { document.querySelector("#health").textContent = "Service online"; })
  .catch(() => { document.querySelector("#health").textContent = "Service unavailable"; });
refresh().catch((error) => message(error.message, true));
