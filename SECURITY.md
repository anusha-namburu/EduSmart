# Security Policy

## Implemented Controls
- **Authentication:** PBKDF2-SHA256 salted password hashing via Werkzeug.
- **CSRF Protection:** Per-session CSRF tokens validated on all unsafe HTTP methods.
- **Authorization:** Role-based access guards (`student`, `teacher`, `admin`) returning HTTP `403`.
- **SQL Safety:** Parameterized SQLite queries with foreign-key enforcement.
- **Uploads:** `secure_filename`, allow-listed extensions, and 16 MB max size enforcement.
