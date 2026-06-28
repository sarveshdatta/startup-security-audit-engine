/**
 * Placeholder landing page.
 *
 * Real pages (login, dashboard, audits, report viewer) are implemented in
 * later milestones. This exists so the application builds during the
 * foundation phase.
 */
export default function HomePage() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center p-8">
      <h1 className="text-2xl font-semibold">Startup Security Audit Engine</h1>
      <p className="mt-2 text-sm text-gray-500">
        Defensive-only security analysis. Foundation scaffold.
      </p>
    </main>
  );
}
