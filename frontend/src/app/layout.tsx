import type { Metadata } from "next";
import { Inter, Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";

const plusJakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["500", "600", "700", "800"],
  variable: "--font-plus-jakarta",
  display: "swap",
});

const inter = Inter({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: "GoodBarber — Votre app montée pour vous",
  description:
    "De votre présence en ligne (ou d'une simple idée) à une application GoodBarber prête à publier : données vérifiées, identité WCAG, Open Data Corsica et déploiement direct.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="fr" className={`${plusJakarta.variable} ${inter.variable}`}>
      <body className="min-h-screen bg-gb-canvas text-gb-ink antialiased selection:bg-gb-surface-ice selection:text-gb-primary-dark">
        {children}
      </body>
    </html>
  );
}
