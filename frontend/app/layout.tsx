import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "MerryMatch — Secret Santa",
  description: "Create a party, invite your friends, and make gifting magical.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
