import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Geospatial Map",
};

export default function MapLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
