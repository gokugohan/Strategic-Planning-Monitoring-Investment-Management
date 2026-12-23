import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Reporting Periods",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
