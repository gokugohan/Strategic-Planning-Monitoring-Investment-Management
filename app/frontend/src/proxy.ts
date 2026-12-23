import { NextResponse, type NextRequest } from "next/server";

/*
 * Content Security Policy: the browser runs only scripts that this server sent
 * (marked with a value that is new on every request), and connects only to the
 * API and the map tile servers. Injected text cannot become a program.
 */
const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8001";
const TILES = "https://*.google.com https://*.basemaps.cartocdn.com https://tile.googleapis.com";
const DEV = process.env.NODE_ENV === "development";

export function proxy(request: NextRequest) {
  const nonce = btoa(crypto.randomUUID());
  const policy = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}'${DEV ? " 'unsafe-eval'" : ""}`,
    "style-src 'self' 'unsafe-inline'",
    `img-src 'self' data: blob: ${API} ${TILES}`,
    "font-src 'self' data:",
    `connect-src 'self' data: blob: ${API} https://tile.googleapis.com${DEV ? " ws:" : ""}`,
    "worker-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");

  const headers = new Headers(request.headers);
  headers.set("x-nonce", nonce);
  headers.set("Content-Security-Policy", policy); // Next.js marks its own scripts with it
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", policy);
  return response;
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|sw.js|manifest.webmanifest|.*\\.(?:png|jpg|svg|ico)$).*)"],
};
