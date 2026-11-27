# Cantina Express

Sistema de pedidos rápidos para cantina. O cliente consulta o cardápio e envia o pedido; a cozinha acompanha o status `RECEBIDO`, `PREPARANDO` e `PRONTO`. A aplicação sobe com Docker Compose, a infraestrutura do laboratório é Terraform na AWS e a entrega contínua publica as imagens no GHCR e atualiza a EC2.

**Disciplina:** Computação em Nuvem — UFRPE.

## Problema

A cantina precisa de um canal único para cardápio, pedido e cozinha, com o banco e as fotos dos produtos fora da internet aberta. O ambiente de execução é o AWS Academy Learner Lab: a role do laboratório não cria usuários, roles nem instance profiles, e as credenciais da sessão são temporárias. O sistema usa o que o lab já oferece (`LabInstanceProfile`), guarda segredos fora do Git e publica cada versão da `main` por um pipeline com teste, build, deploy e verificação.

## Arquitetura

O tráfego HTTP entra pelo Application Load Balancer e chega ao Nginx na EC2. O Nginx entrega o frontend e encaminha `/api/` para a API. Prometheus lê `/metrics` na rede Docker. Imagens de produto ficam num bucket S3 privado; a API devolve uma URL pré-assinada. O RDS aceita conexão só a partir da instância.

```text
Internet
   |
   | HTTP :80
   v
+---------------------------+
| Application Load Balancer |
| health: GET /api/health   |
+-------------+-------------+
              |
              | SG da EC2: 80 só do ALB, 3000 (Grafana), 22 (SSH)
              v
+--------------------------------------------------+
| EC2  Ubuntu 22.04  t3.medium  LabInstanceProfile |
| /opt/cantina-express                             |
|                                                  |
|  frontend (nginx :80) -- /api/ --> backend :8000 |
|  prometheus -- /metrics --> backend              |
|  promtail --> loki --> grafana :3000             |
+------------------------+-------------------------+
                         |                 |
                         | 5432            | API S3 com a role da instância
                         v                 v
              +-------------------+   +----------------------+
              | RDS PostgreSQL    |   | S3 privado           |
              | sem IP público    |   | URL pré-assinada 1h  |
              +-------------------+   +----------------------+

GitHub Actions (push na main ou workflow_dispatch)
  test --> build (GHCR) --> deploy (SCP + SSH + Infisical) --> verify (curl no ALB)
```

O Terraform cria os security groups na VPC default, a EC2, o ALB, o RDS e o bucket. O pipeline envia `docker-compose.prod.yml` e `observability/` para a instância e sobe os containers já publicados no GHCR.

## Stack e justificativas

| Peça | Escolha | Por quê |
| --- | --- | --- |
| API | FastAPI (Python 3.11) | Rotas de cardápio, pedido e health no mesmo processo, com `/metrics` para o Prometheus. |
| Frontend | React + Vite, servido pelo Nginx | O build estático e o proxy de `/api/` ficam na mesma origem, na porta 80 do ALB. |
| Dados | RDS PostgreSQL | Banco privado. O security group libera a porta 5432 só para a EC2. |
| Objetos | S3 privado + URL pré-assinada | O bucket bloqueia ACL e policy públicas. A API assina `GetObject` por 1 hora (`app/backend/s3.py`). O browser baixa a foto com essa URL e não recebe chave da AWS. |
| Credencial AWS | `LabInstanceProfile` | O Learner Lab já entrega esse instance profile. A EC2 o assume e o `boto3` usa a cadeia padrão (metadados da instância). A aplicação não guarda `AWS_ACCESS_KEY_ID` nem `AWS_SECRET_ACCESS_KEY`. |
| Compute | EC2 `t3.medium` + ALB | Uma instância com Docker Compose cabe no lab. O ALB faz o health check em `/api/health` e é o endereço público da aplicação. O user data instala Docker Engine, o plugin Compose e o Infisical CLI, e cria `/opt/cantina-express`. |
| Entrega | GitHub Actions + GHCR | O `GITHUB_TOKEN` do workflow publica e, no deploy, baixa as imagens. O registro fica no próprio GitHub, sem repositório ECR nem permissão extra de IAM. |
| Segredos | Infisical (Universal Auth) | `DATABASE_URL` e `ADMIN_API_KEY` nascem no ambiente `prod` do Infisical e entram no processo só dentro de `infisical run`. O GitHub guarda o que o runner precisa para chegar na EC2 e no Infisical. |
| Observabilidade | Prometheus, Loki, Promtail e Grafana | Métricas da API, logs dos containers e um Grafana na porta 3000 da instância. |
| Infra | Terraform `>= 1.5`, provider AWS `5.31.0` | Região `us-east-1`, VPC default do lab. |

### AWS Academy, `LabInstanceProfile` e URL pré-assinada

O Learner Lab nega criação de IAM (`iam:CreateRole`, `iam:CreateInstanceProfile`, `iam:AttachRolePolicy`). A instância entra com o profile que o lab já provisionou:

```hcl
iam_instance_profile = "LabInstanceProfile"
```

Com isso a API fala com o S3 sem access key no Infisical, no repositório ou na imagem.

O bucket é criado com `block_public_acls`, `ignore_public_acls`, `block_public_policy` e `restrict_public_buckets`. Quem lista o cardápio recebe `image_url` já assinada. A assinatura usa as credenciais temporárias da role da instância e expira em 3600 segundos. Sem bucket público e sem chave de longa duração no cliente.

O refresh do Terraform esbarra na mesma limitação de IAM: antes de aplicar ou destruir, o Terraform relê o estado e chama APIs que a role do lab não autoriza (leitura do instance profile e de recursos de conta). A sessão do Academy também expira. Por isso `apply` e `destroy` rodam com `-refresh=false`: o Terraform usa o state local e segue com o plano, em vez de abortar na leitura.

## Execução local

Na raiz do repositório, com Docker em execução:

```bash
docker compose up -d --build
```

A interface fica em [http://localhost:8080](http://localhost:8080). O Nginx do frontend encaminha `/api/` para o backend. O Postgres do Compose é só local (`postgres` / `postgres`, banco `cantina`). Sem `S3_BUCKET_NAME`, as fotos caem em `app/backend/local_storage/`.

Testes da API, a partir de `app/backend` (a suíte usa SQLite em memória):

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
ruff check . --config ruff.toml
pytest -v
```

No Linux ou macOS, ative o venv com `source .venv/bin/activate`.

## Infraestrutura

Pré-requisitos: Terraform `>= 1.5`, AWS CLI e o Learner Lab **iniciado**. No painel do lab, abra as credenciais temporárias e exporte `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` e `AWS_SESSION_TOKEN` (região `us-east-1`).

Crie a chave SSH e um `terraform.tfvars` que não entra no Git (`*.tfvars` está no `.gitignore`):

```bash
ssh-keygen -t ed25519 -f ~/.ssh/cantina-key -C "cantina-express"
```

```hcl
db_password         = "troque-esta-senha"
ssh_public_key_path = "~/.ssh/cantina-key.pub"
```

Na pasta `infra/terraform`:

```bash
terraform init
terraform apply -refresh=false
```

Confirme o plano e espere o apply. O primeiro boot instala Docker e o Infisical CLI pelo user data; isso leva alguns minutos depois do `apply`. Outputs usados no restante da entrega:

| Output | Uso |
| --- | --- |
| `alb_dns_name` | Secret `ALB_DNS` e endereço público da API |
| `ec2_public_ip` | Secret `EC2_HOST` |
| `rds_endpoint` | Host do `DATABASE_URL` (o output já inclui a porta; use o hostname uma vez) |
| `s3_bucket_name` | Secret `S3_BUCKET_NAME` no Infisical |

Para derrubar o lab no fim da sessão (o RDS está com `skip_final_snapshot` e o bucket com `force_destroy`):

```bash
terraform destroy -refresh=false
```

State (`*.tfstate`) e `terraform.tfvars` ficam na máquina local. Os dois carregam a senha do RDS.

## Pipeline

Arquivo: `.github/workflows/ci-cd.yml`.

Dispara em `push` na `main` e em `workflow_dispatch`. Permissões do workflow: `contents: read` e `packages: write`. Os jobs são sequenciais: se um falha, os seguintes não rodam.

1. **test** — Python 3.11, `requirements.txt` e `requirements-dev.txt`, `ruff check app/backend` e `pytest -v` dentro de `app/backend`.
2. **build** — login no `ghcr.io` com `github.actor` e `GITHUB_TOKEN`. Publica `ghcr.io/<owner>/cantina-express-backend` e `ghcr.io/<owner>/cantina-express-frontend` com as tags `latest` e o SHA do commit. O nome do owner vai em minúsculas, como o GHCR exige. O deploy usa a tag do SHA.
3. **deploy** — copia `docker-compose.prod.yml` e `observability/` para `/opt/cantina-express`. Na EC2, faz `docker login` no GHCR, obtém um token do Infisical com Universal Auth (`--silent --plain`) e sobe a stack com `infisical run --env=prod`.
4. **verify** — até 12 tentativas, com 10 segundos de intervalo, de `GET http://<ALB_DNS>/api/health`. HTTP 200 valida o deploy. Esgotadas as tentativas, o job falha.

O script remoto não usa `set -x`, não executa `docker compose config` e não imprime `INFISICAL_CLIENT_SECRET`, `INFISICAL_TOKEN`, `DATABASE_URL` nem `ADMIN_API_KEY`. Esses valores chegam por variável de ambiente (`envs` do `appleboy/ssh-action`) ou só dentro do `infisical run`. O `GITHUB_TOKEN` entra no `docker login` pela stdin. Ao terminar, o script apaga o token da memória e faz `docker logout`.

Rode o workflow depois do user data concluir e dos secrets abaixo existirem. Na primeira publicação, o GHCR cria os pacotes vinculados ao repositório; o token do job consegue baixá-los na EC2 durante aquele workflow.

### Secrets do GitHub Actions

`GITHUB_TOKEN` é do próprio Actions. Os demais ficam em **Settings → Secrets and variables → Actions**:

| Secret | Conteúdo |
| --- | --- |
| `EC2_HOST` | IP público da EC2 (`ec2_public_ip`), sem usuário e sem porta |
| `EC2_SSH_KEY` | Chave privada inteira, de `BEGIN` a `END`, par da pública registrada pelo Terraform |
| `ALB_DNS` | Hostname do ALB (`alb_dns_name`), sem `http://` |
| `INFISICAL_CLIENT_ID` | Client ID da machine identity (Universal Auth) |
| `INFISICAL_CLIENT_SECRET` | Client Secret dessa identity |
| `INFISICAL_PROJECT_ID` | Project ID do projeto no Infisical |

### Variáveis no Infisical

Projeto com ambiente de slug `prod`. A machine identity precisa de leitura nesse ambiente. O `infisical run` injeta as variáveis no `docker compose`. Deixe `BACKEND_IMAGE` e `FRONTEND_IMAGE` fora do Infisical: o pipeline exporta as tags do SHA e um segredo com o mesmo nome substituiria a imagem publicada.

| Variável | Conteúdo |
| --- | --- |
| `DATABASE_URL` | `postgresql://postgres:<senha>@<host>:5432/cantina` |
| `S3_BUCKET_NAME` | Nome do bucket (`s3_bucket_name`) |
| `AWS_REGION` | `us-east-1` |
| `ADMIN_API_KEY` | Valor do header `X-API-Key` nas rotas administrativas |
| `GF_SECURITY_ADMIN_USER` | Usuário do Grafana (opcional; o padrão do Compose é `admin`) |
| `GF_SECURITY_ADMIN_PASSWORD` | Senha do Grafana |

Chave de acesso da AWS não entra nessa lista. Quem assina a URL do S3 é a role da instância.

## Endpoints

Pelo ALB (e, no Compose local, por [http://localhost:8080](http://localhost:8080)):

| Método | Caminho | Função |
| --- | --- | --- |
| `GET` | `/api/health` | `SELECT 1`. HTTP 200 com banco no ar; 503 se o Postgres não responder. É o health check do ALB e do job `verify`. |
| `GET` | `/api/products` | Cardápio. `image_url` é a URL pré-assinada (1h) ou o arquivo local. |
| `POST` | `/api/products` | Cria produto (`multipart/form-data`) com header `X-API-Key`. |
| `GET` | `/api/orders` | Lista pedidos e itens. |
| `POST` | `/api/orders` | Cria pedido em `RECEBIDO`, ou HTTP 400 se faltar estoque. |
| `PATCH` | `/api/orders/{order_id}/status` | Atualiza para `RECEBIDO`, `PREPARANDO` ou `PRONTO`, com `X-API-Key`. |

Fora do ALB:

| Onde | Caminho | Função |
| --- | --- | --- |
| Rede Docker, `backend:8000` | `GET /metrics` | Prometheus (`http_requests_total`, `http_request_duration_seconds`, `orders_created_total`). O scrape está em `observability/prometheus.yml`. |
| IP público da EC2 | porta `3000` | Grafana. Datasources Prometheus e Loki saem provisionados. O security group da instância libera essa porta. |

## Estrutura do repositório

```text
.
├── .github/workflows/ci-cd.yml
├── app/
│   ├── backend/                 # FastAPI, Dockerfile, testes, ruff.toml
│   └── frontend/                # React + Vite, Dockerfile, nginx.conf
├── infra/terraform/             # ALB, EC2, RDS, S3
├── observability/               # Prometheus, Loki, Promtail, Grafana
├── docker-compose.yml           # Postgres + build local
├── docker-compose.prod.yml      # Imagens do GHCR + observabilidade
├── .env.example
└── README.md
```

## Equipe e Organização do Trabalho

| Integrante                       | Papel / Área                                   | Principais Responsabilidades                                                                                                                                                                                                                                                                                                 |
| -------------------------------- | ---------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Samuel Bezerra de Menezes Junior | Desenvolvimento da Aplicação e Containerização | Desenvolvimento do backend (FastAPI) e frontend (React + Vite + Nginx), persistência de dados, integração com S3 via URLs pré-assinadas, testes automatizados (`pytest`), criação dos Dockerfiles e ambiente local com Docker Compose.                                                                                       |
| Guilherme Oliveira Aroucha       | Infraestrutura como Código (Terraform) e AWS   | Definição e provisionamento automatizado da infraestrutura na AWS via Terraform (VPC/rede, Security Groups, Application Load Balancer, EC2 com `user_data`, RDS PostgreSQL e bucket S3 privado com `LabInstanceProfile`), além do gerenciamento do ciclo de vida dos recursos (`apply`/`destroy`).                           |
| Pedro Galdino Gomes da Silva     | CI/CD, Observabilidade e Gestão de Segredos    | Construção do pipeline automatizado no GitHub Actions (`test`, `build` no GHCR, `deploy` via SSH e `verify` no ALB), configuração do gerenciamento seguro de segredos com Infisical e GitHub Secrets, `docker-compose.prod.yml` e stack de observabilidade (Prometheus, Loki, Promtail e dashboard provisionado no Grafana). |
