# Sharing Scholar via Your Desktop + Cloudflare (Auth Choice 2)

Every friend who opens the Cloudflare Pages URL automatically gets their **own private profile, eligibility filter, and saved tracker** stored in your desktop's PostgreSQL database via a per-browser UUID (`X-User-Id`). No signup screen required — and because the schema uses a real `users` table with UUID foreign keys, you can upgrade to Email/Password or Google OAuth later without rewriting the database.

---

## 1. Lock Down Public Controls in `.env`

Before exposing your desktop API, edit [`.env`](file:///c:/Users/Yordanos/Desktop/Scholar/.env):

```env
# Set a strong random token so only YOU can trigger crawls in Crawler Ops
ADMIN_TOKEN=replace-with-a-long-random-secret

# Allow your Cloudflare Pages domain (comma-separated for multiple)
CORS_ORIGINS=https://scholar.yourdomain.com,http://localhost:3000

# Protect your GPU / Gemini quota
CHAT_RATE_LIMIT_PER_HOUR=40
LIVE_FETCH_RATE_LIMIT_PER_HOUR=10
```

*(Tip: set `LLM_PROVIDER=ollama` if you want \$0 unlimited local inference for friends on your RTX 4000 Ada, or keep `hybrid` for Gemini escalation.)*

---

## 2. Expose ONLY `api:8000` with Cloudflare Tunnel

PostgreSQL (`5433`), SearXNG (`8080`), and Ollama (`11434`) stay **100% private**.

### Option A — Quick test URL (`*.trycloudflare.com`, zero domain needed)
```powershell
docker compose --profile tunnel up --build -d
docker compose logs -f cloudflared
```
Copy the printed `https://xxxx.trycloudflare.com` URL.

### Option B — Custom domain (permanent URL, e.g. `https://api.yourdomain.com`)
1. In **Cloudflare Zero Trust → Networks → Tunnels**, create a tunnel and copy its token.
2. Add a **Public Hostname**: `api.yourdomain.com` → Service: `http://api:8000`.
3. Put the token in `.env`:
   ```env
   CLOUDFLARE_TUNNEL_TOKEN=eyJhIjoi...
   ```
4. Start the stack with the tunnel profile:
   ```powershell
   docker compose --profile tunnel up --build -d
   ```

---

## 3. Deploy the Frontend to Cloudflare Pages

`frontend/next.config.ts` is already set to `output: "export"`, so building outputs static files to `frontend/out/`.

### Option A — Git-connected Cloudflare Pages (auto-deploys on push)
- **Root directory**: `frontend`
- **Build command**: `npm run build`
- **Build output directory**: `out`
- **Environment variable**:
  - `NEXT_PUBLIC_API_URL` = `https://api.yourdomain.com` (or your `trycloudflare.com` URL)

### Option B — Direct CLI upload (`wrangler`)
```powershell
cd c:\Users\Yordanos\Desktop\Scholar\frontend
$env:NEXT_PUBLIC_API_URL="https://api.yourdomain.com"
npm run build
npx wrangler pages deploy out --project-name=scholar
```

---

## 4. Keep Your Desktop Online & Backed Up

- **Windows Power Settings**: Set Sleep to **Never** while plugged in.
- **Unlock Crawler Ops as Admin**: Open `/crawler`, paste your `ADMIN_TOKEN` into the **Admin Mode Locked** bar, and click **Save Token** (stored only in your browser).
- **Backup Postgres anytime**:
  ```powershell
  docker compose exec postgres pg_dump -U scholar scholar > scholar_backup.sql
  ```
