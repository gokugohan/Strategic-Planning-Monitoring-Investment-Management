import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Data Collection",
};

export default function CollectLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
