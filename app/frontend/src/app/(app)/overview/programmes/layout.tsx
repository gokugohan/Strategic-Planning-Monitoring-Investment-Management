import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Government Programmes",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
