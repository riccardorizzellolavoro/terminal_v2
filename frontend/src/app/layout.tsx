import type { Metadata } from "next";
import { JetBrains_Mono } from "next/font/google";
import "./globals.css";

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-mono",
});

export const metadata: Metadata = {
  title: "OpenDesk Terminal",
  description: "Local-first Web-TUI personal financial terminal",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body
        className={`${jetbrainsMono.variable} font-mono bg-[#0a0a0a] text-[#e5e5e5] antialiased selection:bg-[#ff9800]/30 selection:text-[#ff9800]`}
      >
        {children}
      </body>
    </html>
  );
}
