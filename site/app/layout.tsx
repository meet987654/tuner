import type { Metadata } from "next";
import { Hind, Khand } from "next/font/google";
import type { ReactNode } from "react";
import { Footer } from "@/components/Footer";
import { Header } from "@/components/Header";
import { SITE_URL } from "@/site.config";
import "./globals.css";

const khand = Khand({ weight: ["600", "700"], subsets: ["latin", "latin-ext"], variable: "--font-khand" });
const hind = Hind({ weight: ["400", "500", "600"], subsets: ["latin", "latin-ext"], variable: "--font-hind" });

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: { default: "Tuner: speech-to-text tests for Indian numbers", template: "%s | Tuner" },
  description:
    "Tuner is an open-source tool that tests speech-to-text on Hinglish calls: amounts, phone numbers, PINs and IDs.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${khand.variable} ${hind.variable}`}>
      <body>
        <Header />
        <main id="main">{children}</main>
        <Footer />
      </body>
    </html>
  );
}
