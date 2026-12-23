/** Run fn while no other tab runs the same named job (plain call if unsupported). */
export function withLock<T>(name: string, fn: () => Promise<T>): Promise<T> {
  if (typeof navigator === "undefined" || !navigator.locks) return fn();
  return navigator.locks.request(name, fn) as Promise<T>;
}
