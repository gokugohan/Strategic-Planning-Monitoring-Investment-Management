"use client";

import { createContext, useContext } from "react";

export interface Question {
  title: string;
  text?: string;
  action: string;
  danger?: boolean;
}

export interface Asking {
  /** Asks in a dialog; true when the person agrees. */
  ask: (question: Question) => Promise<boolean>;
  /** Runs ``action`` at once, or after a question when it would lose text that
   * is not saved, on the whole page or ``within`` one part of it. */
  leave: (action: () => void, within?: ParentNode | null) => void;
}

export const AskContext = createContext<Asking>({
  ask: () => Promise.resolve(true),
  leave: (action) => action(),
});

export const useAsk = () => useContext(AskContext);
