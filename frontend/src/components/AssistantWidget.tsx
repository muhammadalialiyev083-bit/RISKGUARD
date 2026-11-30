import { FormEvent, useRef, useState } from "react";
import { api } from "../api/client";

type Link = { label: string; href: string };
type ChatMessage = { role: "assistant" | "user"; text: string; links?: Link[] };

const initial: ChatMessage = {
  role: "assistant",
  text: "Salom. Men UzHi Assistantman. BIA, RTO/RPO, risklar yoki rejalar haqida savol berishingiz mumkin.",
};

export function AssistantWidget({ currentPage, onNavigate }: { currentPage: string; onNavigate: (href: string) => void }) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([initial]);
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  function openChat() {
    setOpen(true);
    requestAnimationFrame(() => input.current?.focus());
  }

  async function send(event: FormEvent) {
    event.preventDefault();
    const message = value.trim();
    if (!message || busy) return;
    setMessages((previous) => [...previous, { role: "user", text: message }]);
    setValue("");
    setBusy(true);
    try {
      const result = await api.assistantMessage(message, currentPage);
      setMessages((previous) => [...previous, { role: "assistant", text: result.answer, links: result.source_links }]);
    } catch (error: any) {
      setMessages((previous) => [...previous, { role: "assistant", text: error.message || "Javob olinmadi. Keyinroq qayta urinib ko‘ring." }]);
    } finally {
      setBusy(false);
      requestAnimationFrame(() => input.current?.focus());
    }
  }

  return (
    <section className="assistant-widget" aria-label="UzHi Assistant">
      {open && (
        <div className="assistant-panel" role="dialog" aria-modal="false" aria-label="UzHi Assistant suhbati">
          <header>
            <div>
              <strong>UzHi Assistant</strong>
              <small>BIA, risklar va rejalar bo‘yicha yordam</small>
            </div>
            <button type="button" className="assistant-close" onClick={() => setOpen(false)} aria-label="Assistantni yopish">×</button>
          </header>
          <div className="assistant-messages" aria-live="polite">
            {messages.map((item, index) => (
              <div className={"assistant-message " + item.role} key={index}>
                <p>{item.text}</p>
                {item.links?.map((link) => (
                  <button type="button" className="assistant-link" key={link.href} onClick={() => { onNavigate(link.href); setOpen(false); }}>
                    {link.label}
                  </button>
                ))}
              </div>
            ))}
            {busy && <div className="assistant-message assistant"><p>Javob tayyorlanmoqda…</p></div>}
          </div>
          <form onSubmit={send}>
            <label className="sr-only" htmlFor="assistant-question">Savolingiz</label>
            <input id="assistant-question" ref={input} value={value} onChange={(event) => setValue(event.target.value)} maxLength={1200} placeholder="Savolingizni yozing…" />
            <button type="submit" disabled={busy || !value.trim()}>Yuborish</button>
          </form>
        </div>
      )}
      <button type="button" className="assistant-launcher" onClick={open ? () => setOpen(false) : openChat} aria-expanded={open} aria-label="UzHi Assistantni ochish">
        <span aria-hidden="true">✦</span> Yordamchi
      </button>
    </section>
  );
}
