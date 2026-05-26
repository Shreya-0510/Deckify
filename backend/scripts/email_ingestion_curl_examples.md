# Email Ingestion + Attachment Pipeline (RBAC) Examples

## 0) Login as admin

```bash
ADMIN_TOKEN=$(curl -sS -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@deckify.local","password":"Password123!"}' | jq -r '.access_token')
```

## 1) Send a dev test email to MailHog (admin only)

```bash
curl -i -X POST "http://localhost:8000/api/v1/emails/send-test-email" \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"to_email":"admin@deckify.local","subject":"MailHog Ingestion Test","include_sample_attachments":true}'
```

## 2) Trigger ingestion (admin only)

```bash
curl -i -X POST "http://localhost:8000/api/v1/emails/ingest" \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"provider":"mailhog","account_id":"admin@deckify.local"}'
```

## 2b) Poll ingestion task status (admin only)

Use the `task_id` returned from trigger endpoint.

```bash
curl -i "http://localhost:8000/api/v1/emails/ingest/<TASK_ID>" \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

Expected response shape:

```json
{
  "task_id": "8abdb1da-fb1b-4712-ad2e-bfc3dd7f6496",
  "status": "STARTED",
  "result": null,
  "error": null,
  "started_at": null,
  "finished_at": null
}
```

## 3) List unassigned emails (admin only)

```bash
curl -i "http://localhost:8000/api/v1/emails?unassigned=true" \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

## 4) Assign emails to a project (admin only)

```bash
curl -i -X POST "http://localhost:8000/api/v1/emails/assign" \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"email_ids":["<EMAIL_UUID>"],"project_id":1}'
```

## 5) Unassign emails from projects (admin only)

```bash
curl -i -X POST "http://localhost:8000/api/v1/emails/unassign" \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"email_ids":["<EMAIL_UUID>"]}'
```

## 6) List attachments for an email (admin only)

```bash
curl -i "http://localhost:8000/api/v1/emails/<EMAIL_UUID>/attachments" \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

## 7) Get signed download and preview URLs (admin only)

```bash
curl -i "http://localhost:8000/api/v1/attachments/<ATTACHMENT_UUID>/download" \
  -H "Authorization: Bearer $ADMIN_TOKEN"

curl -i "http://localhost:8000/api/v1/attachments/<ATTACHMENT_UUID>/preview" \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

## 8) Generate deck with project/date filtering (normal users allowed)

```bash
USER_TOKEN=$(curl -sS -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"user@deckify.local","password":"Password123!"}' | jq -r '.access_token')

curl -i -X POST "http://localhost:8000/api/v1/deck/generate" \
  -H "Authorization: Bearer $USER_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"templateId":1,"projectIds":[1],"startDate":"2026-01-01","endDate":"2026-12-31"}'
```

## Logging checks

- Ingestion completion: `event=email_ingestion_completed`
- Cloudinary upload verification: `event=cloudinary_upload_verified`
- Extraction failures (if any): `extract_pdf_failed`, `extract_docx_failed`, `extract_table_failed`

## Future TODOs (non-goals)

- TODO: OCR support for scanned PDFs
- TODO: AI classification of incoming emails
- TODO: Automatic project assignment
- TODO: Gmail OAuth integration
- TODO: Vector embeddings for semantic retrieval
