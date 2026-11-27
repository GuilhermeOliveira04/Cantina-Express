# Cantina Express — Sistema de Pedidos Rápidos em Nuvem

Sistema de pedidos rápidos para cantina, com aplicação web, API e infraestrutura na AWS. A API FastAPI, o frontend React + Vite, o Docker Compose local e o Terraform do Learner Lab já estão no repositório. O pipeline ainda não está implementado.

## Arquitetura (prevista)

- **Frontend:** React + Vite
- **Backend:** FastAPI (Python)
- **Dados:** Amazon RDS (PostgreSQL) e Amazon S3
- **Computação e entrada:** Application Load Balancer + EC2
- **Infraestrutura como código:** Terraform
- **Entrega:** GitHub Actions (jobs `test`, `build`, `deploy`, `verify`)
- **Segredos:** Infisical (nenhum `.env` real e nenhuma credencial no repositório)
- **Observabilidade:** Prometheus, Loki e Grafana

Região padrão: `us-east-1`.

## Árvore de diretórios

```text
.
├── .github/
│   └── workflows/
│       └── ci-cd.yml          # esqueleto comentado: test, build, deploy, verify
├── app/
│   ├── backend/               # FastAPI
│   │   ├── .env.example
│   │   ├── __init__.py
│   │   ├── README.md
│   │   ├── requirements.txt
│   │   ├── main.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── s3.py
│   │   └── logging_config.py
│   └── frontend/              # React + Vite
│       ├── nginx.conf
│       ├── package.json
│       ├── vite.config.js
│       ├── index.html
│       ├── README.md
│       └── src/
├── infra/
│   └── terraform/             # providers, rede, compute, RDS, S3, outputs
│       ├── providers.tf
│       ├── variables.tf
│       ├── network.tf
│       ├── compute.tf
│       ├── database.tf
│       ├── storage.tf
│       └── outputs.tf
├── observability/
│   └── grafana/
│       └── provisioning/
│           ├── datasources/   # .gitkeep
│           └── dashboards/    # .gitkeep
├── .env.example
├── .gitignore
└── README.md
```

## Variáveis de ambiente

O arquivo `.env.example` na raiz lista as chaves, sem valores secretos:

| Variável | Uso |
| --- | --- |
| `DATABASE_URL` | Conexão com o PostgreSQL (RDS) |
| `S3_BUCKET_NAME` | Bucket de objetos |
| `AWS_REGION` | Região AWS (`us-east-1`) |
| `ADMIN_API_KEY` | Chave administrativa da API |

Copie o exemplo para `.env` apenas na máquina local. Não commite `.env`, `*.tfvars` nem `*.tfstate*`.
