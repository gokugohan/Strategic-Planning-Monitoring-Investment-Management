/*
 * Which forms hold text that is not saved yet. A form counts from the first
 * entry until a request that it sent has succeeded, or until it is closed. A
 * part of a page that is not a form says so itself with data-unsaved="true".
 * A form that only filters what is shown carries data-filter.
 */

/** Sent by lib/api after every write: detail is true when it succeeded. */
export const WRITTEN = "spimis:written";

const touched = new Map<HTMLFormElement, "typing" | "sent">();

export function isUnsaved(within: ParentNode = document): boolean {
  for (const form of touched.keys()) {
    if (!form.isConnected) touched.delete(form);
    else if (within.contains(form)) return true;
  }
  return within.querySelector('[data-unsaved="true"]') !== null;
}

/** The person agreed to lose what is in these forms. */
export function forget(within: ParentNode = document) {
  for (const form of touched.keys()) if (within.contains(form)) touched.delete(form);
}

/** Follows the forms of the page; returns how to stop. */
export function watchForms(savedOnDevice: string): () => void {
  const typed = (e: Event) => {
    const form = (e.target as Element).closest?.("form");
    if (form && !form.hasAttribute("data-filter")) touched.set(form, "typing");
  };
  const sent = (e: Event) => {
    const form = e.target as HTMLFormElement;
    if (touched.has(form)) touched.set(form, "sent");
  };
  const settle = (ok: boolean) => {
    for (const [form, state] of touched) {
      if (state !== "sent") continue;
      if (ok) touched.delete(form);
      else touched.set(form, "typing");
    }
  };
  const written = (e: Event) => settle((e as CustomEvent<boolean>).detail);
  const kept = () => settle(true);
  document.addEventListener("input", typed, true);
  document.addEventListener("submit", sent, true);
  window.addEventListener(WRITTEN, written);
  window.addEventListener(savedOnDevice, kept);
  return () => {
    document.removeEventListener("input", typed, true);
    document.removeEventListener("submit", sent, true);
    window.removeEventListener(WRITTEN, written);
    window.removeEventListener(savedOnDevice, kept);
  };
}
