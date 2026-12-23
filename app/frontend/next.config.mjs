// Addresses used before the pages moved under their menu section. Notifications
// and e-mails already sent contain them, so keep these redirects.
const MOVED = [
  ["/planning/goals", "/planning/goals"],
  ["/planning/results-chain", "/planning/results-chain"],
  ["/administration", "/admin/system-health"],
  ["/admin", "/admin"],
  ["/account", "/account"],
  ["/notifications", "/notifications"],
  ["/budget", "/budget"],
  ["/programmes", "/overview/programmes"],
  ["/sectors", "/overview/sectors"],
  ["/inclusion", "/overview/inclusion"],
  ["/planning", "/planning/strategy"],
  ["/indicators", "/planning/indicators"],
  ["/proposals", "/appraisal/proposals"],
  ["/reviewer-hub", "/appraisal/reviews"],
  ["/projects", "/implementation/projects"],
  ["/me", "/monitoring/progress"],
  ["/reporting-periods", "/monitoring/reporting-periods"],
  ["/collect", "/monitoring/collect"],
  ["/documents", "/monitoring/documents"],
  ["/reports", "/evaluation/reports"],
  ["/map", "/evaluation/map"],
];

// The address of a section alone opens its first page.
const SECTIONS = [
  ["/planning", "/planning/strategy"],
  ["/appraisal", "/appraisal/proposals"],
  ["/implementation", "/implementation/projects"],
  ["/monitoring", "/monitoring/progress"],
  ["/evaluation", "/evaluation/reports"],
  ["/admin", "/admin/users"],
];

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  output: "standalone", // what the Docker image runs
  // The Content Security Policy is in src/proxy.ts.
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=()" },
          { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
        ],
      },
    ];
  },
  async redirects() {
    return [
      ...MOVED.map(([from, to]) => ({
        source: `/dashboard${from}/:path*`,
        destination: `${to}/:path*`,
        permanent: true,
      })),
      { source: "/dashboard", destination: "/overview", permanent: true },
      ...SECTIONS.map(([source, destination]) => ({ source, destination, permanent: false })),
    ];
  },
};

export default nextConfig;
