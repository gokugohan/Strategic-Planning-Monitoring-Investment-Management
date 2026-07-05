import type { Metadata, Viewport } from "next";
import { Roboto } from "next/font/google";

import "bootstrap/dist/css/bootstrap.min.css";
import "bootstrap-icons/font/bootstrap-icons.css";
import "react-toastify/dist/ReactToastify.css";
import "./modernadmin-theme.css";
import "./globals.css";
import NextTopLoader from "nextjs-toploader";
import { ToastContainer } from "react-toastify";
import { Providers } from "./providers";
import { ServiceWorkerRegister } from "./sw-register";

const roboto = Roboto({
  weight: ["300", "400", "500", "700"],
  subsets: ["latin"],
  variable: "--font-roboto",
});

export async function generateMetadata(): Promise<Metadata> {
  let favicon = "/logo.png";
  try {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8001";
    const res = await fetch(`${apiUrl}/api/portal/settings/public/`, { 
      next: { revalidate: 60 } 
    });
    if (res.ok) {
      const settings = await res.json();
      if (settings.favicon) {
        favicon = settings.favicon;
      } else if (settings.logo) {
        favicon = settings.logo;
      }
    }
  } catch (err) {
    console.error("Failed to fetch settings for metadata", err);
  }

  return {
    title: {
      template: "%s - Strategic Planning and Investment Management Information System",
      default: "Strategic Planning and Investment Management Information System (SPIMIS)",
    },
    description: "Strategic Planning, Monitoring & Investment Management Information System",
    manifest: "/manifest.webmanifest",
    icons: { icon: favicon },
  };
}

export const viewport: Viewport = {
  themeColor: "#ce1126",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={roboto.variable} suppressHydrationWarning>
      <body>
        <NextTopLoader color="var(--spimis-primary)" showSpinner={false} />
        <Providers>{children}</Providers>
        <ServiceWorkerRegister />
        <ToastContainer position="top-right" autoClose={3000} hideProgressBar theme="colored" />
      </body>
    </html>
  );
}
