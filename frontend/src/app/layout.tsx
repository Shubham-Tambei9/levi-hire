import type { Metadata } from "next";
import { Suspense } from "react";
import { Geist, Geist_Mono } from "next/font/google";
import { Nav } from "@/components/Nav";
import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Levi Hire: hire like you have a recruiting team",
  description:
    "Six AI agents source, research, screen and fact-check candidates, then draft outreach you approve.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body className={`${geistSans.variable} ${geistMono.variable} min-h-screen bg-bg antialiased`}>
        <Suspense fallback={<div className="h-14 border-b border-line" />}>
          <Nav />
        </Suspense>
        <main>{children}</main>
        <footer className="mt-24 border-t border-line print:hidden">
          <div className="mx-auto flex max-w-7xl flex-col gap-2 px-4 py-6 font-mono text-[11px] uppercase tracking-[0.14em] text-faint sm:flex-row sm:items-center sm:justify-between sm:px-6">
            <p>Levi Hire · Team Levi · Homingo Hackathon 2026</p>
            <p>Crustdata · Olostep · GitHub · n8n</p>
          </div>
        </footer>
      </body>
    </html>
  );
}
