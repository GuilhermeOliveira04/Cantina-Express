import { useEffect, useMemo, useState } from "react";
import { createOrder, formatBRL, getProducts, imageSrc } from "./api.js";

function ProductPhoto({ product }) {
  const src = imageSrc(product.image_url);
  const [failed, setFailed] = useState(false);

  if (!src || failed) {
    return (
      <div className="photo fallback" aria-hidden="true">
        <span>{product.name.trim().slice(0, 1).toUpperCase() || "?"}</span>
      </div>
    );
  }

  return (
    <img
      className="photo"
      src={src}
      alt=""
      onError={() => setFailed(true)}
    />
  );
}

export default function Catalog() {
  const [products, setProducts] = useState([]);
  const [cart, setCart] = useState({});
  const [customerName, setCustomerName] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [formError, setFormError] = useState("");
  const [success, setSuccess] = useState(null);

  async function loadProducts() {
    const data = await getProducts();
    setProducts(data);
    setCart((current) => {
      const next = {};
      for (const [id, quantity] of Object.entries(current)) {
        const product = data.find((item) => item.id === Number(id));
        if (!product || product.stock <= 0) continue;
        next[id] = Math.min(quantity, product.stock);
      }
      return next;
    });
  }

  useEffect(() => {
    let active = true;
    setLoading(true);
    getProducts()
      .then((data) => {
        if (active) setProducts(data);
      })
      .catch((error) => {
        if (active) setLoadError(error.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const lines = useMemo(
    () =>
      Object.entries(cart)
        .map(([id, quantity]) => {
          const product = products.find((item) => item.id === Number(id));
          if (!product || quantity <= 0) return null;
          return { product, quantity, lineTotal: product.price * quantity };
        })
        .filter(Boolean),
    [cart, products],
  );

  const total = lines.reduce((sum, line) => sum + line.lineTotal, 0);

  function changeQuantity(product, delta) {
    setSuccess(null);
    setFormError("");
    setCart((current) => {
      const quantity = current[product.id] || 0;
      const nextQuantity = quantity + delta;
      if (nextQuantity <= 0) {
        const next = { ...current };
        delete next[product.id];
        return next;
      }
      if (nextQuantity > product.stock) return current;
      return { ...current, [product.id]: nextQuantity };
    });
  }

  async function submitOrder(event) {
    event.preventDefault();
    setFormError("");
    setSuccess(null);
    if (!customerName.trim()) {
      setFormError("Informe o nome de quem vai retirar o pedido.");
      return;
    }
    if (lines.length === 0) {
      setFormError("Adicione ao menos um item ao carrinho.");
      return;
    }
    setSubmitting(true);
    try {
      const order = await createOrder(
        customerName.trim(),
        lines.map((line) => ({
          product_id: line.product.id,
          quantity: line.quantity,
        })),
      );
      setSuccess(order);
      setCart({});
      setCustomerName("");
      await loadProducts();
    } catch (error) {
      setFormError(error.message);
      try {
        await loadProducts();
      } catch {
        // Mantém o cardápio anterior se a atualização falhar.
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="layout">
      <div>
        <div className="section-head">
          <h2>Cardápio</h2>
          <p>Escolha os itens e envie o pedido para a cozinha.</p>
        </div>
        {loading && <p className="muted">Carregando cardápio...</p>}
        {loadError && <p className="banner error">{loadError}</p>}
        {!loading && !loadError && products.length === 0 && (
          <p className="empty">Nenhum produto cadastrado ainda.</p>
        )}
        <div className="product-grid">
          {products.map((product) => {
            const inCart = cart[product.id] || 0;
            const soldOut = product.stock <= 0;
            return (
              <article className="card" key={product.id}>
                <ProductPhoto product={product} />
                <div className="card-body">
                  <div className="card-title">
                    <h3>{product.name}</h3>
                    <strong>{formatBRL(product.price)}</strong>
                  </div>
                  <p className="description">{product.description || "Sem descrição."}</p>
                  <p className={soldOut ? "stock out" : "stock"}>
                    {soldOut ? "Esgotado" : `${product.stock} em estoque`}
                  </p>
                  <div className="qty">
                    <button
                      type="button"
                      onClick={() => changeQuantity(product, -1)}
                      disabled={inCart === 0}
                      aria-label={`Remover ${product.name}`}
                    >
                      −
                    </button>
                    <span>{inCart}</span>
                    <button
                      type="button"
                      onClick={() => changeQuantity(product, 1)}
                      disabled={soldOut || inCart >= product.stock}
                      aria-label={`Adicionar ${product.name}`}
                    >
                      +
                    </button>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      </div>

      <aside className="panel">
        <h2>Carrinho</h2>
        {lines.length === 0 ? (
          <p className="muted">Nenhum item selecionado.</p>
        ) : (
          <ul className="cart-list">
            {lines.map((line) => (
              <li key={line.product.id}>
                <span>
                  {line.quantity}× {line.product.name}
                </span>
                <strong>{formatBRL(line.lineTotal)}</strong>
              </li>
            ))}
          </ul>
        )}
        <p className="total">
          Total <strong>{formatBRL(total)}</strong>
        </p>
        <form onSubmit={submitOrder} className="stack">
          <label>
            Nome do cliente
            <input
              value={customerName}
              onChange={(event) => setCustomerName(event.target.value)}
              maxLength={200}
              placeholder="Quem vai retirar"
              autoComplete="name"
            />
          </label>
          {formError && (
            <p className="banner error" role="alert">
              {formError}
            </p>
          )}
          {success && (
            <p className="banner success" role="status">
              Pedido #{success.id} enviado. Total {formatBRL(success.total_amount)}. Status{" "}
              {success.status}.
            </p>
          )}
          <button className="primary" type="submit" disabled={submitting}>
            {submitting ? "Enviando..." : "Finalizar pedido"}
          </button>
        </form>
      </aside>
    </section>
  );
}
