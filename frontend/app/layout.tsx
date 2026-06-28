import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Startup Security Audit Engine",
  description:
    "Defensive-only security analysis for cloud infrastructure: risk " +
    "identification, compliance mapping, and remediation guidance.",
};

/**
 * Root layout for the App Router. Wraps every page.
 */
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
