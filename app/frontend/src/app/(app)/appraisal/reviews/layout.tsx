import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Reviewer Hub",
};

export default function ReviewerHubLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
