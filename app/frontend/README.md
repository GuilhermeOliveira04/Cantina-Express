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

`nginx.conf` é o config principal da imagem (próxima etapa). Ele escuta na porta 80, serve `dist` em `/usr/share/nginx/html` e faz proxy de `/api/` para `http://backend:8000` sem tirar o prefixo.
