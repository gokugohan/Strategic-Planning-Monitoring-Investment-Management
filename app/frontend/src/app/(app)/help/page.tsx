"use client";

import { useEffect, useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { LoadFailed } from "@/components/LoadFailed";
import { useI18n } from "@/lib/i18n";

/** The user guide in the language of the screen (files in public/help). */
export default function HelpPage() {
  const { t, locale } = useI18n();
  const [text, setText] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let current = true;
    setText(null);
    setFailed(false);
    fetch(`/help/user-guide.${locale}.md`)
      .then((r) => (r.ok ? r.text() : Promise.reject(new Error(r.statusText))))
      .then((guide) => {
        if (!current) return;
        // The line that links to the other languages: the menu at the top does that here.
        setText(guide.replace(/^.*\]\(user-guide\.\w+\.md\).*$/m, ""));
      })
      .catch(() => current && setFailed(true));
    return () => {
      current = false;
    };
  }, [locale, attempt]);

  if (failed) return <LoadFailed onRetry={() => setAttempt(attempt + 1)} />;
  if (text === null) return <p className="text-secondary">{t("c.loading")}</p>;
  return (
    <div className="card">
      <div className="card-body p-lg-5">
        <article className="guide" lang={locale}>
          <Markdown
            remarkPlugins={[remarkGfm]}
            components={{
              h1: ({ children }) => <h1 className="h3 mb-3">{children}</h1>,
              table: ({ children }) => (
                <div className="table-responsive" tabIndex={0} role="region" aria-label={t("shell.help")}>
                  <table>{children}</table>
                </div>
              ),
            }}
          >
            {text}
          </Markdown>
        </article>
      </div>
    </div>
  );
}
