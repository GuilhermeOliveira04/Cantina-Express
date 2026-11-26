# Frontend — Cantina Express

Aplicação **React + Vite** do cardápio e do painel da cozinha. As chamadas usam caminhos relativos `/api`. Em desenvolvimento, o Vite encaminha `/api` e `/local_storage` para `http://localhost:8000`.

## Executar

Na pasta `app/frontend`, com o backend em `http://localhost:8000`:

```bash
npm install
npm run dev
```

O build de produção sai em `dist/`:

```bash
npm run build
```

## Nginx

`nginx.conf` entra na imagem como `/etc/nginx/conf.d/default.conf`. Escuta na porta 80, serve o build em `/usr/share/nginx/html` e faz proxy de `/api/` e `/local_storage/` para `http://backend:8000`, sem tirar o prefixo `/api`.
