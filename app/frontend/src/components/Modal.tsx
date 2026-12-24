"use client";

import { useEffect, useId, useRef, type ReactNode } from "react";

import { useAsk } from "@/lib/ask";
import { useI18n } from "@/lib/i18n";

/** A dialog. The browser keeps the keyboard inside it, closes it on Escape and
 * returns to the button that opened it. Closing it with text that is not saved
 * asks first. */
export function Modal({
  title,
  onClose,
  children,
  footer,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
}) {
  const { t } = useI18n();
  const { leave } = useAsk();
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      className="app-dialog shadow"
      aria-labelledby={id}
      onCancel={(e) => {
        e.preventDefault();
        leave(onClose, ref.current);
      }}
    >
      <div className="d-flex align-items-center justify-content-between gap-3 p-3 border-bottom">
        <h2 id={id} className="h5 mb-0">
          {title}
        </h2>
        <button type="button" className="btn-close" aria-label={t("c.close")} onClick={() => leave(onClose, ref.current)} />
      </div>
      <div className="p-3">{children}</div>
      {footer && <div className="d-flex justify-content-end gap-2 p-3 border-top">{footer}</div>}
    </dialog>
  );
}

/** Asks before something that is hard to undo. */
export function Confirm({
  title,
  children,
  action,
  danger,
  busy,
  error,
  onConfirm,
  onClose,
}: {
  title: string;
  children?: ReactNode;
  action: string;
  danger?: boolean;
  busy?: boolean;
  error?: string;
  onConfirm: () => void;
  onClose: () => void;
}) {
  const { t } = useI18n();
  return (
    <Modal
      title={title}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-outline-secondary" onClick={onClose}>
            {t("c.cancel")}
          </button>
          <button
            type="button"
            className={`btn ${danger ? "btn-danger" : "btn-primary"}`}
            disabled={busy}
            onClick={onConfirm}
          >
            {action}
          </button>
        </>
      }
    >
      {children}
      {error && (
        <div className="alert alert-danger py-2 small mt-3 mb-0" role="alert">
          {error}
        </div>
      )}
    </Modal>
  );
}
