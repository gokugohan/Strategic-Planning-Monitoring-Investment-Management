import type { Metadata, Viewport } from "next";
import { Roboto } from "next/font/google";
import { headers } from "next/headers";

import "bootstrap/dist/css/bootstrap.min.css";
import "bootstrap-icons/font/bootstrap-icons.css";
import "react-toastify/dist/ReactToastify.css";
import "./modernadmin-theme.css";
import "./globals.css";
import { API_BASE } from "@/lib/api";
import NextTopLoader from "nextjs-toploader";
import { ToastContainer } from "react-toastify";
import { Providers } from "./providers";
import { ServiceWorkerRegister } from "./sw-register";

const roboto = Roboto({
  weight: ["300", "400", "500", "700"],
  subsets: ["latin"],
  variable: "--font-roboto",
});

// Inside the server network the API can have another address than for browsers.
const SERVER_API = process.env.API_INTERNAL_URL || API_BASE;

function forBrowser(address: string): string {
  const { pathname, search } = new URL(address);
  return `${API_BASE}${pathname}${search}`;
}

export async function generateMetadata(): Promise<Metadata> {
  let favicon = "/logo.png";
  let titleTemplate = "%s - Strategic Planning and Investment Management Information System";
  let defaultTitle = "Strategic Planning and Investment Management Information System (SPIMIS)";
  let description = "Strategic Planning, Monitoring & Investment Management Information System";

  try {
    const res = await fetch(`${SERVER_API}/api/portal/settings/public/`, {
      headers: { "X-Forwarded-Proto": "https" },
      next: { revalidate: 60 },
      signal: AbortSignal.timeout(3000),
    });
    if (res.ok) {
      const settings = await res.json();
      if (settings.favicon) {
        favicon = forBrowser(settings.favicon);
      } else if (settings.logo) {
        favicon = forBrowser(settings.logo);
      }
      if (settings.portal_name) {
        titleTemplate = `%s - ${settings.portal_name}`;
        defaultTitle = `${settings.portal_name} (${settings.portal_short_name || 'SPIMIS'})`;
      }
      if (settings.portal_tagline) {
        description = settings.portal_tagline;
      }
    }
  } catch (err) {
    console.error("Failed to fetch settings for metadata", err);
  }

  return {
    title: {
      template: titleTemplate,
      default: defaultTitle,
    },
    description: description,
    manifest: "/manifest.webmanifest",
    icons: { icon: favicon },
  };
}

export const viewport: Viewport = {
  themeColor: "#ce1126",
};

export default async function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  const nonce = (await headers()).get("x-nonce") ?? undefined; // set in src/proxy.ts
  return (
    <html lang="en" className={roboto.variable} suppressHydrationWarning>
      <body>
        <NextTopLoader nonce={nonce} color="var(--spimis-primary)" showSpinner={false} />
        <Providers nonce={nonce}>{children}</Providers>
        <ServiceWorkerRegister />
        <ToastContainer position="top-right" autoClose={3000} hideProgressBar theme="colored" />
      </body>
    </html>
  );
}
