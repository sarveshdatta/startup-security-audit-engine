# frontend

Next.js (App Router) + TypeScript + Tailwind CSS web application for the
Startup Security Audit Engine.

> Placeholder package. Tooling and code are added in later tasks
> (see spec Tasks 1.4 onward).

## Structure

| Path          | Purpose                                                     |
| ------------- | ----------------------------------------------------------- |
| `app/`        | App Router pages (login, dashboard, audits)                 |
| `components/` | UI components (ScoreGauge, UploadWorkflow, ReportViewer, …)  |
| `lib/`        | API client, auth helpers, hooks (TanStack Query)            |
| `stores/`     | Zustand client-side state                                   |
| `tests/`      | Component and end-to-end tests                              |
