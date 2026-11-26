# Backend — Cantina Express

API **FastAPI** dos pedidos. Frontend e Terraform ficam fora desta etapa.

## Executar

Na pasta `app/backend`, com Python 3.11+ e PostgreSQL acessível:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Se `DATABASE_URL` não estiver definida, a API usa `postgresql://postgres:postgres@localhost:5432/cantina`. O banco `cantina` precisa existir. Na subida, `create_all` cria as tabelas que ainda não existem e não altera nem apaga colunas. Se o Postgres estiver fora, o processo sobe e `GET /api/health` responde 503.

## Testes

No CI e na máquina local, a partir de `app/backend`:

```bash
pip install -r requirements-dev.txt
pytest -v
```

A suíte usa SQLite em memória. Não precisa de PostgreSQL nem de credencial AWS.

## Variáveis

Lidas com `os.getenv`. Não há credencial da AWS no código: o `boto3` usa a cadeia padrão (na EC2, o role da instância).

| Variável | Default |
| --- | --- |
| `DATABASE_URL` | `postgresql://postgres:postgres@localhost:5432/cantina` |
| `S3_BUCKET_NAME` | vazio (imagens em `local_storage/`) |
| `AWS_REGION` | `us-east-1` |
| `ADMIN_API_KEY` | `dev-admin-key` |
| `CORS_ORIGINS` | `*` |

## Rotas

- `GET /api/health` — `SELECT 1`
- `GET /metrics` — Prometheus (`http_requests_total`, `http_request_duration_seconds`, `orders_created_total`)
- `GET /api/products` — lista produtos; `image_url` é URL pré-assinada (1h) ou URL local
- `POST /api/products` — `multipart/form-data` e header `X-API-Key`
- `GET /api/orders` — pedidos com itens
- `POST /api/orders` — cria pedido `RECEBIDO` ou HTTP 400 se faltar estoque
- `PATCH /api/orders/{order_id}/status` — `RECEBIDO`, `PREPARANDO` ou `PRONTO`, com `X-API-Key`
- `GET /api/uploads/{image_key}` — arquivo do fallback local

Logs JSON saem no stdout. `ADMIN_API_KEY` e `DATABASE_URL` não são registrados.
