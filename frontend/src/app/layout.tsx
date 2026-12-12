import type { Metadata } from "next";
import localFont from "next/font/local";
import RootClient from "@/components/RootClient";
import "./globals.css";

// The fonts are stored in this repo, so the build does not download anything
// from Google. A Google Fonts download failed on Vercel with
// "Cannot read properties of null (reading '1')" in next/font.
const spaceGrotesk = localFont({
  src: "./fonts/space-grotesk-latin.woff2",
  weight: "300 700",
  style: "normal",
  display: "swap",
  variable: "--font-space-grotesk",
  fallback: ["system-ui", "sans-serif"],
});

const ibmPlex = localFont({
  src: "./fonts/ibm-plex-sans-latin.woff2",
  weight: "100 700",
  style: "normal",
  display: "swap",
  variable: "--font-ibm-plex-sans",
  fallback: ["system-ui", "sans-serif"],
});

const jetbrains = localFont({
  src: "./fonts/jetbrains-mono-latin.woff2",
  weight: "100 800",
  style: "normal",
  display: "swap",
  variable: "--font-jetbrains-mono",
  fallback: ["ui-monospace", "monospace"],
});

export const metadata: Metadata = {
  title: "RAILSETU — Connecting Journeys. Predicting Tomorrow.",
  description: "Advanced AI-powered railway intelligence platform for Indian Railways",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className={`${spaceGrotesk.variable} ${ibmPlex.variable} ${jetbrains.variable} antialiased min-h-screen`}>
        <RootClient>{children}</RootClient>
      </body>
    </html>
  );
}