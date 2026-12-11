import "./globals.css";
import type { Metadata } from "next";
import { Fraunces, Nunito } from "next/font/google";

// Fonts are downloaded at build time and served from this app (no request to Google from users' browsers).
const display = Fraunces({ subsets: ["latin"], variable: "--font-display", axes: ["SOFT", "WONK"], display: "swap" });
const body = Nunito({ subsets: ["latin"], variable: "--font-body", display: "swap" });

export const metadata: Metadata = {
  title: "MerryMatch — Secret Santa",
  description: "Create a party, invite your friends, and make gifting magical.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en" className={`${display.variable} ${body.variable}`}><body>{children}</body></html>;
}
