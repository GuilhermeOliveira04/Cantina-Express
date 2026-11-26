export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function errorFromResponse(response) {
  let message = `Falha na requisição (${response.status}).`;
  try {
    const data = await response.json();
    if (typeof data.detail === "string" && data.detail.trim()) {
      message = data.detail;
    } else if (Array.isArray(data.detail)) {
      const text = data.detail
        .map((item) => item?.msg || item?.message || "")
        .filter(Boolean)
        .join(" ");
      if (text) message = text;
    }
  } catch {
    // Resposta sem JSON.
  }
  return new ApiError(message, response.status);
}

export function authMessage(error) {
  if (error?.status === 401 || error?.status === 403) {
    return "Chave de API inválida ou sem permissão. Confira o campo X-API-Key.";
  }
  return error?.message || "Não foi possível concluir a operação.";
}

async function request(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) throw await errorFromResponse(response);
  if (response.status === 204) return null;
  return response.json();
}

export function getProducts() {
  return request("/api/products");
}

export function getOrders() {
  return request("/api/orders");
}

export function createOrder(customerName, items) {
  return request("/api/orders", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      customer_name: customerName,
      items,
    }),
  });
}

export function createProduct(apiKey, fields, imageFile) {
  const body = new FormData();
  body.append("name", fields.name);
  body.append("description", fields.description);
  body.append("price", fields.price);
  body.append("stock", fields.stock);
  if (imageFile) body.append("image", imageFile);
  return request("/api/products", {
    method: "POST",
    headers: { "X-API-Key": apiKey },
    body,
  });
}

export function updateOrderStatus(apiKey, orderId, status) {
  return request(`/api/orders/${orderId}/status`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      "X-API-Key": apiKey,
    },
    body: JSON.stringify({ status }),
  });
}

export function formatBRL(value) {
  return Number(value).toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL",
  });
}

export function imageSrc(imageUrl) {
  if (!imageUrl) return null;
  try {
    const parsed = new URL(imageUrl, window.location.origin);
    if (
      parsed.pathname.startsWith("/api/") ||
      parsed.pathname.startsWith("/local_storage")
    ) {
      return `${parsed.pathname}${parsed.search}`;
    }
    return imageUrl;
  } catch {
    return imageUrl.startsWith("/") ? imageUrl : null;
  }
}
