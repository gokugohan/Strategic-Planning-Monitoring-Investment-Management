"use client";

import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import { Confirm } from "@/components/Modal";
import { AskContext, type Question } from "@/lib/ask";
import { useI18n } from "@/lib/i18n";
import { QUEUE_CHANGED } from "@/lib/offlineQueue";
import { forget, isUnsaved, watchForms } from "@/lib/unsaved";

/** The part of the browser's Navigation API used here; older browsers lack it. */
interface BackOrForward extends Event {
  navigationType: string;
  destination: { key: string };
}
interface Navigation extends EventTarget {
  traverseTo: (key: string) => { finished: Promise<unknown> };
}

/** Questions in the look of the portal, and a warning before unsaved text is lost. */
export function AskProvider({ children }: { children: ReactNode }) {
  const { t } = useI18n();
  const [question, setQuestion] = useState<Question | null>(null);
  const answer = useRef<(yes: boolean) => void>(() => {});
  const leaving = useRef(false); // the person has agreed to lose the text

  const ask = useCallback((next: Question) => {
    answer.current(false); // an older question that was never answered
    setQuestion(next);
    return new Promise<boolean>((resolve) => {
      answer.current = resolve;
    });
  }, []);
  const reply = (yes: boolean) => {
    setQuestion(null);
    answer.current(yes);
  };

  const leave = useCallback(
    async (action: () => void, within?: ParentNode | null) => {
      if (
        isUnsaved(within ?? document) &&
        !(await ask({
          title: t("Leave without saving?"),
          text: t("What you entered is not saved and will be lost."),
          action: t("Leave without saving"),
          danger: true,
        }))
      )
        return;
      forget(within ?? document);
      leaving.current = true;
      action();
      // Following a link and going back take a moment to start.
      setTimeout(() => (leaving.current = false), 500);
    },
    [ask, t],
  );

  useEffect(() => watchForms(QUEUE_CHANGED), []);

  useEffect(() => {
    const unload = (e: BeforeUnloadEvent) => {
      if (!leaving.current && isUnsaved()) e.preventDefault();
    };
    const click = (e: MouseEvent) => {
      if (leaving.current || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
      const link = (e.target as Element).closest?.("a");
      if (!link?.href || link.target === "_blank" || link.hasAttribute("download")) return;
      const to = new URL(link.href);
      // Another site and a file of the server do not go through here; the
      // browser asks by itself when the page is really left.
      if (to.origin !== location.origin || to.pathname === location.pathname || !isUnsaved()) return;
      e.preventDefault();
      e.stopPropagation();
      leave(() => link.click());
    };
    const travel = (event: Event) => {
      const e = event as BackOrForward;
      if (e.navigationType !== "traverse" || !e.cancelable || leaving.current || !isUnsaved()) return;
      e.preventDefault();
      leave(() => {
        navigation?.traverseTo(e.destination.key).finished.catch(() => {});
      });
    };
    const navigation = (window as unknown as { navigation?: Navigation }).navigation;
    window.addEventListener("beforeunload", unload);
    document.addEventListener("click", click, true);
    navigation?.addEventListener("navigate", travel);
    return () => {
      window.removeEventListener("beforeunload", unload);
      document.removeEventListener("click", click, true);
      navigation?.removeEventListener("navigate", travel);
    };
  }, [leave]);

  const value = useMemo(() => ({ ask, leave }), [ask, leave]);
  return (
    <AskContext.Provider value={value}>
      {children}
      {question && (
        <Confirm
          title={question.title}
          action={question.action}
          danger={question.danger}
          onConfirm={() => reply(true)}
          onClose={() => reply(false)}
        >
          {question.text && <p className="mb-0">{question.text}</p>}
        </Confirm>
      )}
    </AskContext.Provider>
  );
}
