# Single sign-on and HTTPS

KDAPT signs users in through **kdapt-auth** with any combination of:

| Method | `AUTH_PROVIDERS` value | Needs |
| --- | --- | --- |
| Email + password | `local` | nothing (accounts created by an admin) |
| Microsoft (Entra ID / Microsoft 365) | `microsoft` | app registration in the karyatech.com tenant |
| Google (Workspace) | `google` | OAuth client in a Google Cloud project of the karyatech.com Workspace |

All settings live in `docker/.env`. Sign-in options are read at runtime: after
changing them, restart kdapt-auth (`docker compose --env-file .env up -d kdapt-auth`).
No rebuild is needed.

Whatever the method, only `ALLOWED_EMAIL_DOMAINS` addresses (karyatech.com) get
in. Microsoft sign-in is pinned to the configured tenant. Google sign-in is
pinned to the Workspace domain (`hd` claim) and needs a verified email.

## 1. Decide the public URL

SSO providers only redirect back to registered URLs, and anything other than
`localhost` must be **HTTPS**. Set:

```
PUBLIC_URL=https://kdapt.example.com      # what users type in the browser
```

The redirect URI to register with both providers is:

```
<PUBLIC_URL>/api/auth/sso/callback
e.g. https://kdapt.example.com/api/auth/sso/callback
```

For local development also register `http://localhost:3000/api/auth/sso/callback`.

## 2. Microsoft Entra ID

The karyatech.com tenant ID is `c113852b-6df0-4882-9ac4-da9aa82b8714`
(already in `.env`). An Entra admin does the following:

1. **Entra admin center → Identity → Applications → App registrations → New registration**
   - Name: `KDAPT`
   - Supported account types: **Accounts in this organizational directory only (single tenant)**
   - Redirect URI: platform **Web**, the callback URL from step 1
2. On the app's **Overview** page copy the **Application (client) ID**.
3. **Certificates & secrets → Client secrets → New client secret**. Copy the
   **Value** (not the Secret ID) right away. Note the expiry date, because sign-in
   stops working when the secret expires.
4. **Authentication**: add the localhost redirect URI too, if you need it.
5. Optional: **Token configuration → Add optional claim → ID → email**.
   Without it, KDAPT uses the user principal name (normally the same as the email).

`.env`:

```
MICROSOFT_TENANT_ID=c113852b-6df0-4882-9ac4-da9aa82b8714
MICROSOFT_CLIENT_ID=<application (client) id>
MICROSOFT_CLIENT_SECRET=<client secret value>
```

## 3. Google Workspace

This only works if karyatech.com is a **Google Workspace** domain. A personal
Google account that merely uses a karyatech.com address is rejected by design.

1. In **Google Cloud console**, pick or create a project owned by the karyatech.com organization.
2. **APIs & Services → OAuth consent screen**: User type **Internal**
   (Workspace users only). Scopes: `openid`, `email`, `profile`.
3. **APIs & Services → Credentials → Create credentials → OAuth client ID**
   - Application type: **Web application**
   - Authorized redirect URIs: the callback URL(s) from step 1
4. Copy the client ID and client secret.

`.env`:

```
GOOGLE_CLIENT_ID=<client id>.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=<client secret>
GOOGLE_HOSTED_DOMAIN=          # blank = first ALLOWED_EMAIL_DOMAINS entry
```

## 4. Accounts and access

- `SSO_AUTO_PROVISION=true`: a karyatech.com user signing in for the first
  time gets an account with **no access**. An admin then assigns a role in
  **Settings → Users & Roles**. Set it to `false` to allow only accounts an admin
  created beforehand.
- Existing accounts are linked by email on their first SSO sign-in. For example,
  the bootstrap admin can sign in with Microsoft right away.
- To disable password sign-in, remove `local` from `AUTH_PROVIDERS`. Make sure
  an admin can sign in with SSO **first**.
- kdapt-auth logs the enabled methods at startup, and warns about any listed
  method that is missing credentials:
  `docker compose logs kdapt-auth | grep -i "sign-in"`

## 5. HTTPS: Caddy or nginx

wren-ui needs a proxy in front that terminates TLS and forwards
`X-Forwarded-Proto`/`Host`. Pick **one** of the two options below.

### Option A: bundled Caddy (server without its own web server)

```
# docker/.env
PUBLIC_DOMAIN=kdapt.example.com      # DNS A record -> this server; ports 80+443 open
PUBLIC_URL=https://kdapt.example.com
WREN_UI_BIND_ADDRESS=127.0.0.1       # UI only reachable through Caddy

docker compose --env-file .env --profile proxy up -d
```

Caddy gets and renews a Let's Encrypt certificate automatically, and streams
answers without buffering. Config: `docker/caddy/Caddyfile`.

### Option B: the server's existing nginx

Use `docker/nginx/kdapt.conf.example`. It already handles the three things
nginx's defaults would break:

- streamed answers: `proxy_buffering off`
- long AI and planning requests: `proxy_read_timeout 600s`
- snapshot uploads: `client_max_body_size 100m`

Set `WREN_UI_BIND_ADDRESS=127.0.0.1` and `PUBLIC_URL`, and don't start the
`proxy` profile.

In both options only wren-ui is exposed. The AI service, engine, kdapt-auth and
prompt-edit publish on `INTERNAL_BIND_ADDRESS` (127.0.0.1) only.
