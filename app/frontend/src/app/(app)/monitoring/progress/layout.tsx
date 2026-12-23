import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Monitoring & Evaluation",
};

export default function MeLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
