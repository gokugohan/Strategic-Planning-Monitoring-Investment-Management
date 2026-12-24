/*
 * Download part of a page as a PDF or JPG (TOR: every dashboard downloadable).
 * The capture is drawn in the light theme whatever the reader uses, without
 * the page's own buttons and filters (anything marked data-export-ignore),
 * and PDF pages break between table rows, cards and headings, not through
 * them. html-to-image and jsPDF load only when someone downloads.
 */

export type ExportFormat = "pdf" | "jpg" | "png";

/** Elements a PDF page may end after without cutting anything in half. */
const BREAK_AFTER = "tr, .card, h1, h2, h3, h4, h5, h6, figure, p, .row > *, li";
const MAX_CANVAS = 16000; // browsers refuse larger canvases

function nextFrame() {
  return new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
}

/** Run ``work`` with the page in its print state: light theme, controls hidden. */
async function inPrintState<T>(nodes: HTMLElement[], work: () => Promise<T>): Promise<T> {
  const root = document.documentElement;
  const theme = root.getAttribute("data-bs-theme");
  root.setAttribute("data-bs-theme", "light");
  nodes.forEach((n) => n.classList.add("exporting"));
  try {
    // Two frames: styles recalculated, then charts repainted.
    await nextFrame();
    await nextFrame();
    return await work();
  } finally {
    nodes.forEach((n) => n.classList.remove("exporting"));
    if (theme === null) root.removeAttribute("data-bs-theme");
    else root.setAttribute("data-bs-theme", theme);
  }
}

function slug(text: string) {
  return (
    text
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "") || "export"
  );
}

function save(url: string, filename: string) {
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
}

/** Places (in CSS pixels from the node's top) where a page may end. */
function breakPoints(node: HTMLElement): number[] {
  const top = node.getBoundingClientRect().top;
  const points = new Set<number>();
  node.querySelectorAll<HTMLElement>(BREAK_AFTER).forEach((el) => {
    const box = el.getBoundingClientRect();
    if (box.height > 0) points.add(Math.round(box.bottom - top));
  });
  return [...points].sort((a, b) => a - b);
}

/** A whole page brings the references under it along; a chart does not. */
function withReferences(node: HTMLElement): HTMLElement[] {
  const references = document.getElementById("references")?.closest("section");
  return references && references.parentElement === node.parentElement ? [node, references] : [node];
}

const GAP = 24; // CSS pixels between the parts

/** The parts below each other in one picture, with the places where a page may end. */
async function capture(nodes: HTMLElement[]) {
  const { toCanvas } = await import("html-to-image");
  const height = nodes.reduce((sum, n) => sum + n.scrollHeight + GAP, 0);
  const ratio = Math.min(2, MAX_CANVAS / Math.max(height, ...nodes.map((n) => n.scrollWidth), 1));
  const pictures: HTMLCanvasElement[] = [];
  const breaks: number[] = [];
  let top = 0;
  for (const node of nodes) {
    const from = top;
    breaks.push(...breakPoints(node).map((b) => b + from));
    const picture = await toCanvas(node, {
      pixelRatio: ratio,
      backgroundColor: "#ffffff",
      cacheBust: true,
      style: { margin: "0" },
      filter: (n) => !(n instanceof HTMLElement && n.dataset.exportIgnore !== undefined),
    });
    pictures.push(picture);
    top += picture.height / ratio + GAP;
  }
  if (pictures.length === 1) return { canvas: pictures[0], ratio, breaks };

  const canvas = document.createElement("canvas");
  canvas.width = Math.max(...pictures.map((p) => p.width));
  canvas.height = Math.ceil((top - GAP) * ratio);
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("No canvas");
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  let y = 0;
  for (const picture of pictures) {
    ctx.drawImage(picture, 0, Math.round(y));
    y += picture.height + GAP * ratio;
  }
  return { canvas, ratio, breaks };
}

/**
 * Download ``node`` as an image or a multi-page PDF named after ``title``.
 * The PDF has a title line on the first page and the date and page number on each.
 */
export async function exportNode(node: HTMLElement, title: string, format: ExportFormat): Promise<void> {
  const stamp = new Date();
  const day = [stamp.getFullYear(), stamp.getMonth() + 1, stamp.getDate()].map((n) => String(n).padStart(2, "0")).join("-");
  const name = `${slug(title)}-${day}`;
  const parts = withReferences(node);
  const { canvas, ratio, breaks } = await inPrintState(parts, () => capture(parts));

  if (format !== "pdf") {
    const type = format === "png" ? "image/png" : "image/jpeg";
    save(canvas.toDataURL(type, 0.92), `${name}.${format}`);
    return;
  }

  const { jsPDF } = await import("jspdf");
  const landscape = canvas.width > canvas.height * 0.9;
  const pdf = new jsPDF({ orientation: landscape ? "landscape" : "portrait", unit: "mm", format: "a4" });
  const pageW = pdf.internal.pageSize.getWidth();
  const pageH = pdf.internal.pageSize.getHeight();
  const margin = 12;
  const head = 10; // title line on the first page
  const foot = 8;
  const width = pageW - margin * 2;
  const mmPerPx = width / (canvas.width / ratio); // CSS px → mm

  // Cut the capture into page-high slices, each ending at a break point.
  const slices: [number, number][] = [];
  let from = 0;
  const total = canvas.height / ratio;
  while (from < total - 1) {
    const room = (pageH - margin * 2 - foot - (slices.length === 0 ? head : 0)) / mmPerPx;
    let to = Math.min(from + room, total);
    if (to < total) {
      const fits = breaks.filter((b) => b > from + room * 0.4 && b <= to);
      if (fits.length) to = fits[fits.length - 1];
    }
    slices.push([from, to]);
    from = to;
  }

  const when = stamp.toLocaleString("en-GB", { dateStyle: "short", timeStyle: "short" });
  slices.forEach(([a, b], i) => {
    if (i > 0) pdf.addPage();
    const part = document.createElement("canvas");
    part.width = canvas.width;
    part.height = Math.ceil((b - a) * ratio);
    const ctx = part.getContext("2d");
    if (!ctx) return;
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, part.width, part.height);
    ctx.drawImage(canvas, 0, Math.floor(a * ratio), canvas.width, part.height, 0, 0, canvas.width, part.height);
    let y = margin;
    if (i === 0) {
      pdf.setFont("helvetica", "bold");
      pdf.setFontSize(13);
      pdf.setTextColor(33, 37, 41);
      pdf.text(title, margin, y + 4);
      y += head;
    }
    pdf.addImage(part.toDataURL("image/jpeg", 0.92), "JPEG", margin, y, width, (b - a) * mmPerPx);
    pdf.setFont("helvetica", "normal");
    pdf.setFontSize(8);
    pdf.setTextColor(108, 117, 125);
    pdf.text(`SPIMIS · ${title} · Downloaded ${when}`, margin, pageH - margin / 2);
    pdf.text(`Page ${i + 1} of ${slices.length}`, pageW - margin, pageH - margin / 2, { align: "right" });
  });
  pdf.save(`${name}.pdf`);
}
