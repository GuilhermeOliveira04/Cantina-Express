import { useEffect, useState } from "react";
import {
  authMessage,
  createProduct,
  formatBRL,
  getOrders,
  getProducts,
  updateOrderStatus,
} from "./api.js";

const STORAGE_KEY = "cantina.adminApiKey";
const NEXT_STATUS = {
  RECEBIDO: "PREPARANDO",
  PREPARANDO: "PRONTO",
};

function readStoredKey() {
  try {
    return sessionStorage.getItem(STORAGE_KEY) || "";
  } catch {
    return "";
  }
}

function itemLabel(item, products) {
  const product = products.find((entry) => entry.id === item.product_id);
  const name = product?.name || `Produto ${item.product_id}`;
  return `${item.quantity}× ${name} (${formatBRL(item.unit_price)})`;
}

export default function Admin() {
  const [apiKey, setApiKey] = useState(readStoredKey);
  const [products, setProducts] = useState([]);
  const [orders, setOrders] = useState([]);
  const [loadError, setLoadError] = useState("");
  const [formError, setFormError] = useState("");
  const [formSuccess, setFormSuccess] = useState("");
  const [statusError, setStatusError] = useState("");
  const [saving, setSaving] = useState(false);
  const [updatingId, setUpdatingId] = useState(null);
  const [form, setForm] = useState({
    name: "",
    description: "",
    price: "",
    stock: "",
    image: null,
  });

  useEffect(() => {
    try {
      sessionStorage.setItem(STORAGE_KEY, apiKey);
    } catch {
      // sessionStorage indisponível: a chave fica só no estado desta aba.
    }
  }, [apiKey]);

  async function loadBoard() {
    const [productList, orderList] = await Promise.all([getProducts(), getOrders()]);
    setProducts(productList);
    setOrders([...orderList].sort((a, b) => b.id - a.id));
    setLoadError("");
  }

  useEffect(() => {
    let active = true;
    loadBoard()
      .catch((error) => {
        if (active) setLoadError(error.message);
      });
    return () => {
      active = false;
    };
  }, []);

  function updateField(event) {
    const { name, value, files } = event.target;
    setForm((current) => ({
      ...current,
      [name]: files ? files[0] || null : value,
    }));
  }

  async function submitProduct(event) {
    event.preventDefault();
    setFormError("");
    setFormSuccess("");
    const key = apiKey.trim();
    if (!key) {
      setFormError("Informe a chave de API antes de cadastrar um produto.");
      return;
    }
    const price = Number(form.price);
    const stock = Number(form.stock);
    if (!form.name.trim() || !Number.isFinite(price) || price <= 0 || !Number.isInteger(stock) || stock < 0) {
      setFormError("Preencha nome, preço maior que zero e estoque inteiro.");
      return;
    }
    setSaving(true);
    try {
      const created = await createProduct(
        key,
        {
          name: form.name.trim(),
          description: form.description.trim(),
          price: String(price),
          stock: String(stock),
        },
        form.image,
      );
      setFormSuccess(`${created.name} entrou no cardápio.`);
      setForm({ name: "", description: "", price: "", stock: "", image: null });
      event.target.reset();
      await loadBoard();
    } catch (error) {
      setFormError(authMessage(error));
    } finally {
      setSaving(false);
    }
  }

  async function advance(order) {
    setStatusError("");
    const key = apiKey.trim();
    const next = NEXT_STATUS[order.status];
    if (!next) return;
    if (!key) {
      setStatusError("Informe a chave de API antes de atualizar o pedido.");
      return;
    }
    setUpdatingId(order.id);
    try {
      await updateOrderStatus(key, order.id, next);
      await loadBoard();
    } catch (error) {
      setStatusError(authMessage(error));
    } finally {
      setUpdatingId(null);
    }
  }

  return (
    <section className="admin">
      <div className="panel key-panel">
        <label>
          Chave de API (X-API-Key)
          <input
            type="password"
            value={apiKey}
            onChange={(event) => setApiKey(event.target.value)}
            autoComplete="off"
            placeholder="Informe a chave administrativa"
          />
        </label>
        <p className="muted">A chave fica só nesta aba do navegador, em sessionStorage.</p>
      </div>

      <div className="admin-grid">
        <form className="panel stack" onSubmit={submitProduct}>
          <h2>Cadastrar produto</h2>
          <label>
            Nome
            <input name="name" value={form.name} onChange={updateField} maxLength={200} required />
          </label>
          <label>
            Descrição
            <textarea name="description" value={form.description} onChange={updateField} rows={3} />
          </label>
          <div className="split">
            <label>
              Preço (R$)
              <input
                name="price"
                type="number"
                min="0.01"
                step="0.01"
                value={form.price}
                onChange={updateField}
                required
              />
            </label>
            <label>
              Estoque
              <input
                name="stock"
                type="number"
                min="0"
                step="1"
                value={form.stock}
                onChange={updateField}
                required
              />
            </label>
          </div>
          <label>
            Foto
            <input name="image" type="file" accept="image/*" onChange={updateField} />
          </label>
          {formError && (
            <p className="banner error" role="alert">
              {formError}
            </p>
          )}
          {formSuccess && (
            <p className="banner success" role="status">
              {formSuccess}
            </p>
          )}
          <button className="primary" type="submit" disabled={saving}>
            {saving ? "Salvando..." : "Cadastrar produto"}
          </button>
        </form>

        <div className="panel">
          <div className="section-head">
            <h2>Pedidos</h2>
            <button type="button" onClick={() => loadBoard().catch((error) => setLoadError(error.message))}>
              Atualizar
            </button>
          </div>
          {loadError && <p className="banner error">{loadError}</p>}
          {statusError && (
            <p className="banner error" role="alert">
              {statusError}
            </p>
          )}
          {orders.length === 0 && !loadError && <p className="muted">Nenhum pedido ainda.</p>}
          <ul className="orders">
            {orders.map((order) => {
              const next = NEXT_STATUS[order.status];
              return (
                <li key={order.id} className="order">
                  <div className="order-top">
                    <strong>Pedido #{order.id}</strong>
                    <span className={`badge ${order.status.toLowerCase()}`}>{order.status}</span>
                  </div>
                  <p>{order.customer_name}</p>
                  <ul>
                    {order.items.map((item) => (
                      <li key={item.id}>{itemLabel(item, products)}</li>
                    ))}
                  </ul>
                  <p className="total">
                    Total <strong>{formatBRL(order.total_amount)}</strong>
                  </p>
                  {next && (
                    <button
                      type="button"
                      className="primary"
                      disabled={updatingId === order.id}
                      onClick={() => advance(order)}
                    >
                      {updatingId === order.id ? "Atualizando..." : `Avançar para ${next}`}
                    </button>
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      </div>
    </section>
  );
}
