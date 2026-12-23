import type { Metadata } from "next";
import { Anek_Tamil, Tiro_Tamil } from "next/font/google";
import type { ReactNode } from "react";
import { Nav } from "@/components/Nav";
import "./globals.css";

const ui = Anek_Tamil({ subsets: ["latin", "latin-ext", "tamil"], variable: "--font-ui" });
const text = Tiro_Tamil({ weight: "400", style: ["normal", "italic"], subsets: ["latin", "latin-ext", "tamil"], variable: "--font-text" });

export const metadata: Metadata = { title: "வேர்ச்சொல் Verchol", description: "Review unclear Tamil word origins" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${ui.variable} ${text.variable}`}>
      <body>
        <Nav />
        {children}
      </body>
    </html>
  );
}
