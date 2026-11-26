import hmac
import os
import time
from contextlib import asynccontextmanager
from decimal import Decimal

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload
from starlette.exceptions import HTTPException as StarletteHTTPException

from database import SessionLocal, get_db, init_db
from logging_config import get_logger, setup_logging
from models import Order, OrderItem, OrderStatus, Product
from schemas import OrderCreate, OrderOut, OrderStatusUpdate, ProductOut
from s3 import bucket_configured, local_file_path, presigned_url, store_image

setup_logging()
logger = get_logger("cantina")

ADMIN_API_KEY = os.getenv("ADMIN_API_KEY", "dev-admin-key")

REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total de requisições HTTP",
    ["method", "route", "status_code"],
)
REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "Latência das requisições HTTP em segundos",
    ["method", "route"],
)
ORDERS_CREATED = Counter(
    "orders_created_total",
    "Total de pedidos criados",
)


def _cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "*")
    origins = [item.strip() for item in raw.split(",") if item.strip()]
    return origins or ["*"]


def _keys_match(provided: str, expected: str) -> bool:
    if len(provided) != len(expected):
        return False
    return hmac.compare_digest(provided, expected)


def require_admin(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
    if x_api_key is None or not _keys_match(x_api_key, ADMIN_API_KEY):
        raise HTTPException(status_code=401, detail="API key inválida")


def build_image_url(image_key: str | None, request: Request, product_id: int | None) -> str | None:
    if not image_key:
        return None
    if image_key.startswith("local/"):
        base = str(request.base_url).rstrip("/")
        return f"{base}/api/uploads/{image_key}"
    if not bucket_configured():
        return None
    try:
        return presigned_url(image_key)
    except Exception as exc:
        logger.error(
            "Falha ao gerar URL pré-assinada",
            extra={
                "event": "presign_failed",
                "product_id": product_id,
                "error_type": type(exc).__name__,
            },
        )
        return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    try:
        init_db()
        logger.info("Tabelas verificadas", extra={"event": "db_ready"})
    except Exception as exc:
        logger.error(
            "Falha ao inicializar o banco",
            extra={"event": "db_init_failed", "error_type": type(exc).__name__},
        )
    yield


class MetricsMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("path") == "/metrics":
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "GET")
        status_code = 500
        started = time.perf_counter()

        async def send_wrapper(message):
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            route = scope.get("route")
            path = getattr(route, "path", None) or "unmatched"
            elapsed = time.perf_counter() - started
            REQUEST_COUNT.labels(method, path, str(status_code)).inc()
            REQUEST_LATENCY.labels(method, path).observe(elapsed)


app = FastAPI(title="Cantina Express", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(MetricsMiddleware)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    if isinstance(exc, StarletteHTTPException):
        return await http_exception_handler(request, exc)
    if isinstance(exc, RequestValidationError):
        return await request_validation_exception_handler(request, exc)
    logger.error(
        "Erro inesperado",
        extra={
            "event": "unexpected_error",
            "status_code": 500,
            "error_type": type(exc).__name__,
        },
    )
    return JSONResponse(status_code=500, content={"detail": "Erro interno"})


@app.get("/api/health")
def health():
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except Exception as exc:
        logger.error(
            "Banco indisponível",
            extra={
                "event": "health_db_failed",
                "status_code": 503,
                "error_type": type(exc).__name__,
            },
        )
        return JSONResponse(
            status_code=503,
            content={"status": "error", "database": "disconnected"},
        )
    finally:
        db.close()


@app.get("/metrics")
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/api/products", response_model=list[ProductOut])
def list_products(request: Request, db: Session = Depends(get_db)):
    products = db.scalars(select(Product).order_by(Product.id)).all()
    payload: list[ProductOut] = []
    for product in products:
        item = ProductOut.model_validate(product)
        item.image_url = build_image_url(product.image_key, request, product.id)
        payload.append(item)
    return payload


@app.post("/api/products", response_model=ProductOut, status_code=201)
def create_product(
    request: Request,
    name: str = Form(..., min_length=1, max_length=200),
    description: str = Form(""),
    price: Decimal = Form(..., gt=0),
    stock: int = Form(..., ge=0),
    image: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
    _: None = Depends(require_admin),
):
    cleaned_name = name.strip()
    if not cleaned_name:
        raise HTTPException(status_code=400, detail="Nome do produto não pode ser vazio")

    image_key = None
    if image is not None and image.filename:
        image_key = store_image(image.file, image.filename, image.content_type)

    product = Product(
        name=cleaned_name,
        description=description.strip(),
        price=price,
        stock=stock,
        image_key=image_key,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    logger.info(
        "Produto criado",
        extra={"event": "product_created", "product_id": product.id},
    )
    body = ProductOut.model_validate(product)
    body.image_url = build_image_url(product.image_key, request, product.id)
    return body


@app.get("/api/uploads/{image_key:path}")
def download_local_upload(image_key: str):
    path = local_file_path(image_key)
    if path is None:
        raise HTTPException(status_code=404, detail="Arquivo não encontrado")
    return FileResponse(path)


@app.get("/api/orders", response_model=list[OrderOut])
def list_orders(db: Session = Depends(get_db)):
    orders = db.scalars(
        select(Order).options(selectinload(Order.items)).order_by(Order.id)
    ).all()
    return orders


@app.post("/api/orders", response_model=OrderOut, status_code=201)
def create_order(payload: OrderCreate, db: Session = Depends(get_db)):
    quantities: dict[int, int] = {}
    for item in payload.items:
        quantities[item.product_id] = quantities.get(item.product_id, 0) + item.quantity
    product_ids = sorted(quantities)

    products = db.scalars(
        select(Product)
        .where(Product.id.in_(product_ids))
        .order_by(Product.id)
        .with_for_update()
    ).all()
    by_id = {product.id: product for product in products}

    problems: list[str] = []
    for product_id in product_ids:
        product = by_id.get(product_id)
        requested = quantities[product_id]
        if product is None:
            problems.append(f"Produto {product_id} não encontrado.")
            continue
        if product.stock < requested:
            logger.warning(
                "Estoque insuficiente",
                extra={
                    "event": "insufficient_stock",
                    "product_id": product_id,
                    "status_code": 400,
                },
            )
            problems.append(
                f"Estoque insuficiente para o produto {product_id} ({product.name}): "
                f"disponível {product.stock}, solicitado {requested}."
            )

    if problems:
        db.rollback()
        raise HTTPException(status_code=400, detail=" ".join(problems))

    total = Decimal("0.00")
    order = Order(
        customer_name=payload.customer_name,
        status=OrderStatus.RECEBIDO,
        total_amount=Decimal("0.00"),
    )
    db.add(order)
    db.flush()

    for product_id in product_ids:
        product = by_id[product_id]
        quantity = quantities[product_id]
        product.stock -= quantity
        total += (product.price * quantity).quantize(Decimal("0.01"))
        db.add(
            OrderItem(
                order_id=order.id,
                product_id=product_id,
                quantity=quantity,
                unit_price=product.price,
            )
        )

    order.total_amount = total.quantize(Decimal("0.01"))
    db.commit()
    ORDERS_CREATED.inc()
    logger.info(
        "Pedido criado",
        extra={"event": "order_created", "order_id": order.id},
    )
    created = db.scalar(
        select(Order).options(selectinload(Order.items)).where(Order.id == order.id)
    )
    return created


@app.patch("/api/orders/{order_id}/status", response_model=OrderOut)
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    db: Session = Depends(get_db),
    _: None = Depends(require_admin),
):
    order = db.scalar(
        select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
    )
    if order is None:
        raise HTTPException(status_code=404, detail="Pedido não encontrado")
    order.status = payload.status
    db.commit()
    logger.info(
        "Status do pedido atualizado",
        extra={"event": "order_status_updated", "order_id": order.id, "status_code": 200},
    )
    return db.scalar(
        select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
    )
