import type { Metadata } from "next";

import { PublicShell } from "@/components/public/PublicShell";

export const metadata: Metadata = {
  title: "Development results",
  description: "Progress of Timor-Leste's national development indicators.",
};

export default function PublicLayout({ children }: { children: React.ReactNode }) {
  return <PublicShell>{children}</PublicShell>;
}
