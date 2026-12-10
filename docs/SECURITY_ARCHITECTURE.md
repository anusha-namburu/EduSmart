# EduSmart Security Architecture

- **Password Hashing:** PBKDF2-SHA256 with 16-byte salt (`app/security.py`).
- **CSRF Defense:** Session-bound cryptographic token checked on all non-GET requests.
- **RBAC Guards:** `@role_required(...)` enforces strict separation between student, teacher, and admin routes.
- **File Uploads:** Extension allow-list, UUID filename generation, and 16 MB size cap.
- **SQL Injection Prevention:** Parameterized `?` bindings across all SQLite queries.
