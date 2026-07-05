import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Project Proposals",
};

export default function ProposalsLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
