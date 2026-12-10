# EduSmart UI Design System

- **Palette:** Primary Blue (`#2563eb`), Clean Surface (`#ffffff`), Light Purple (`#ede9fe` / `#7c3aed`) defined as CSS variables in `app/static/css/style.css`.
- **Dark Mode:** `[data-theme="dark"]` overrides persisted in `localStorage` via `app/static/js/main.js`.
- **Layouts:** Public pages extend `base.html`; authenticated workspaces extend `dashboard_base.html` with a responsive sidebar.
