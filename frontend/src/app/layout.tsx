import type { Metadata, Viewport } from "next";
import Script from "next/script";
import { Instrument_Sans, IBM_Plex_Mono, Newsreader } from "next/font/google";
import { ServiceWorkerRegistrar } from "@/components/offline/service-worker-registrar";
import { MessageProvider } from "@/components/offline/message-provider";
import "./globals.css";

const instrumentSans = Instrument_Sans({
  variable: "--font-instrument-sans",
  subsets: ["latin"],
  display: "swap",
});

const newsreader = Newsreader({
  variable: "--font-newsreader",
  subsets: ["latin"],
  display: "swap",
  weight: ["400", "500", "600"],
});

const plexMono = IBM_Plex_Mono({
  variable: "--font-plex-mono",
  subsets: ["latin"],
  display: "swap",
  weight: ["400", "500", "600"],
});

export const metadata: Metadata = {
  title: {
    default: "BunotiQ — Pharmacy POS",
    template: "%s — BunotiQ",
  },
  description:
    "Pharmacy inventory, sales and prescriptions management dashboard.",
  applicationName: "BunotiQ",
  icons: {
    icon: "/favicon.svg",
    apple: "/icons/icon-192.png",
  },
  manifest: "/manifest.webmanifest",
  referrer: "strict-origin-when-cross-origin",
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f4f4ee" },
    { media: "(prefers-color-scheme: dark)", color: "#0d1116" },
  ],
  colorScheme: "light dark",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${instrumentSans.variable} ${newsreader.variable} ${plexMono.variable} h-full antialiased`}
    >
      <head>
        {/* Static bootstrap file; keeps the theme flash out without inline script. */}
        <Script src="/theme-init.js" strategy="beforeInteractive" />
      </head>
      <body
        suppressHydrationWarning
        className="min-h-full bg-background text-foreground font-sans"
      >
        <MessageProvider>
          {children}
          <ServiceWorkerRegistrar />
        </MessageProvider>
      </body>
    </html>
  );
}