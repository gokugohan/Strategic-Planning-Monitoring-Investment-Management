import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Administrative Tasks",
};

export default function AdministrationLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
