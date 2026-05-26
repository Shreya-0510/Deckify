# RBAC Curl Examples (Local Dev)

Prerequisite: backend stack running from `backend/`:

```bash
docker compose up -d --build
```

Seed users (created on startup):
- Admin: `admin@deckify.local` / `Password123!`
- User: `user@deckify.local` / `Password123!`

## 1) Login and extract tokens

```bash
ADMIN_TOKEN=$(curl -sS -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@deckify.local","password":"Password123!"}' | jq -r '.access_token')

USER_TOKEN=$(curl -sS -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"user@deckify.local","password":"Password123!"}' | jq -r '.access_token')
```

## 2) Admin can create project (should be 200)

```bash
curl -i -X POST "http://localhost:8000/api/v1/projects" \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"Alpha","department":"Finance","description":"Q1 planning"}'
```

## 3) Normal user cannot create project (should be 403)

```bash
curl -i -X POST "http://localhost:8000/api/v1/projects" \
  -H "Authorization: Bearer $USER_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"Beta","department":"Ops","description":"Denied for non-admin"}'
```

## 4) Any authenticated user can list projects (should be 200)

```bash
curl -i "http://localhost:8000/api/v1/projects" \
  -H "Authorization: Bearer $USER_TOKEN"
```

## 5) Delete project: user denied (403), admin allowed (200)

Replace `<PROJECT_ID>` with an ID from create/list response.

```bash
curl -i -X DELETE "http://localhost:8000/api/v1/projects/<PROJECT_ID>" \
  -H "Authorization: Bearer $USER_TOKEN"

curl -i -X DELETE "http://localhost:8000/api/v1/projects/<PROJECT_ID>" \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```
