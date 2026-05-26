Alembic migration scripts are stored in `alembic/versions`.

Current revision file:
- `20260228_01_semantic_template_inference.py`

This codebase still keeps startup compatibility DDL in `app/main.py` for local/dev bootstrap.
In environments with Alembic configured, run migrations before starting workers/API.
