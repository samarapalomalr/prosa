// Chamadas à API. Erros viram exceções com a mensagem em português que o servidor mandou.
export class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status; }
}

export async function api(path, { method = "GET", body } = {}) {
  let res;
  try {
    res = await fetch(`/api${path}`, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
      credentials: "same-origin"
    });
  } catch {
    throw new ApiError("Sem conexão com o servidor. Confira a internet e tente de novo.", 0);
  }
  let data = null;
  try { data = await res.json(); } catch { /* resposta vazia */ }
  if (!res.ok) {
    let msg = data && data.detail;
    if (Array.isArray(msg)) msg = "Confira os campos e tente de novo.";
    if (res.status === 503 || res.status === 502) msg = "O servidor está acordando. Espere uns segundos e tente de novo.";
    throw new ApiError(msg || "Algo deu errado. Tente de novo.", res.status);
  }
  return data;
}
