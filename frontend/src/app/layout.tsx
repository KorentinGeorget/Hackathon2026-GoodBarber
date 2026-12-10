import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "GoodBarber — Votre app montée pour vous",
  description:
    "De votre présence en ligne (ou d'une simple idée) à une application GoodBarber prête à publier : données vérifiées, identité WCAG et déploiement direct.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="fr">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        {/* eslint-disable-next-line @next/next/no-page-custom-font */}
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap"
        />
      </head>
      <body className="min-h-screen bg-gb-canvas text-gb-ink antialiased selection:bg-gb-surface-ice selection:text-gb-primary-dark">
        {children}
      </body>
    </html>
  );
}
