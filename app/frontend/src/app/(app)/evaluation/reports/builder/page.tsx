import { redirect } from "next/navigation";

// The report builder became the filters on the Reports page.
export default function ReportBuilderPage() {
  redirect("/evaluation/reports");
}
