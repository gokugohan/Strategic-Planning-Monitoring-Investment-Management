import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Indicators",
};

export default function IndicatorsLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
