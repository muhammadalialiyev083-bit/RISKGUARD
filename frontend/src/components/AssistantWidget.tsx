import { FormEvent, useEffect, useRef, useState } from "react";
import { api, type AssistantChatMessage, type AssistantConversation } from "../api/client";

const welcome: AssistantChatMessage = {
  role: "assistant",
  text: "Salom. Men UzHi Assistantman. BIA, RTO/RPO, risklar yoki rejalar haqida savol berishingiz mumkin.",
};

function messageOf(error: unknown) {
  return error instanceof Error ? error.message : "So‘rov bajarilmadi. Qayta urinib ko‘ring.";
}

export function AssistantWidget({ currentPage, onNavigate }: { currentPage: string; onNavigate: (href: string) => void }) {
  const [open, setOpen] = useState(false);
  const [view, setView] = useState<"list" | "chat">("list");
  const [conversations, setConversations] = useState<AssistantConversation[]>([]);
  const [nextOffset, setNextOffset] = useState<number | null>(null);
  const [listLoading, setListLoading] = useState(false);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [title, setTitle] = useState("Yangi suhbat");
  const [messages, setMessages] = useState<AssistantChatMessage[]>([welcome]);
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);
  const [chatLoading, setChatLoading] = useState(false);
  const [error, setError] = useState("");
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [showEnd, setShowEnd] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const launcher = useRef<HTMLButtonElement>(null);
  const scrollArea = useRef<HTMLDivElement>(null);
  const requestGeneration = useRef(0);
  const listGeneration = useRef(0);
  const busyRef = useRef(false);
  const stickToBottom = useRef(true);

  useEffect(() => () => { requestGeneration.current += 1; }, []);

  useEffect(() => {
    if (view !== "chat" || !stickToBottom.current) return;
    const area = scrollArea.current;
    if (area) {
      area.scrollTop = area.scrollHeight;
      setShowEnd(false);
    }
  }, [messages, busy, view]);

  async function loadList(offset = 0) {
    const generation = ++listGeneration.current;
    setListLoading(true);
    setError("");
    try {
      const result = await api.assistantConversations(offset);
      if (generation !== listGeneration.current) return;
      setConversations((previous) => offset === 0 ? result.results : [
        ...previous, ...result.results.filter((row) => !previous.some((item) => item.id === row.id)),
      ]);
      setNextOffset(result.next_offset);
    } catch (reason) {
      if (generation === listGeneration.current) setError(messageOf(reason));
    } finally {
      if (generation === listGeneration.current) setListLoading(false);
    }
  }

  function openChat() {
    setOpen(true);
    setView("list");
    setConfirmId(null);
    void loadList();
  }

  function closeChat() {
    setOpen(false);
    setConfirmId(null);
    requestAnimationFrame(() => launcher.current?.focus());
  }

  function newChat() {
    requestGeneration.current += 1;
    setView("chat");
    setChatLoading(false);
    setConversationId(null);
    setTitle("Yangi suhbat");
    setMessages([welcome]);
    setValue("");
    setError("");
    setConfirmId(null);
    setShowEnd(false);
    stickToBottom.current = true;
    requestAnimationFrame(() => input.current?.focus());
  }

  async function selectChat(row: AssistantConversation) {
    const generation = ++requestGeneration.current;
    setView("chat");
    setChatLoading(true);
    setConversationId(row.id);
    setTitle(row.title);
    setMessages([]);
    setError("");
    setConfirmId(null);
    setShowEnd(false);
    stickToBottom.current = true;
    try {
      const result = await api.assistantConversation(row.id);
      if (generation !== requestGeneration.current) return;
      setMessages(result.messages);
    } catch (reason) {
      if (generation === requestGeneration.current) setError(messageOf(reason));
    } finally {
      if (generation === requestGeneration.current) {
        setChatLoading(false);
        requestAnimationFrame(() => input.current?.focus());
      }
    }
  }

  function backToList() {
    requestGeneration.current += 1;
    setView("list");
    setChatLoading(false);
    setConfirmId(null);
    setError("");
    void loadList();
  }

  async function deleteChat(id: string) {
    setDeleting(true);
    setError("");
    try {
      await api.deleteAssistantConversation(id);
      listGeneration.current += 1;
      setListLoading(false);
      setConversations((previous) => previous.filter((row) => row.id !== id));
      setConfirmId(null);
      if (conversationId === id && view === "chat") backToList();
      else void loadList();
    } catch (reason) {
      setError(messageOf(reason));
    } finally {
      setDeleting(false);
    }
  }

  async function send(event: FormEvent) {
    event.preventDefault();
    const message = value.trim();
    if (!message || busyRef.current || chatLoading) return;
    const generation = requestGeneration.current;
    const selectedId = conversationId;
    busyRef.current = true;
    stickToBottom.current = true;
    setMessages((previous) => [...previous, { role: "user", text: message }]);
    setValue("");
    setError("");
    setBusy(true);
    try {
      const result = await api.assistantMessage(message, currentPage, selectedId);
      if (generation !== requestGeneration.current) return;
      setMessages((previous) => [...previous, {
        role: "assistant", text: result.answer, links: result.source_links,
      }]);
      if (!selectedId && result.conversation_id) {
        setConversationId(result.conversation_id);
        setTitle(message.slice(0, 100));
      }
    } catch (reason) {
      if (generation !== requestGeneration.current) return;
      setMessages((previous) => previous.slice(0, -1));
      setValue(message);
      setError(messageOf(reason));
    } finally {
      busyRef.current = false;
      if (generation === requestGeneration.current) {
        setBusy(false);
        requestAnimationFrame(() => input.current?.focus());
      }
    }
  }

  function onScroll() {
    const area = scrollArea.current;
    if (!area) return;
    const distance = area.scrollHeight - area.scrollTop - area.clientHeight;
    stickToBottom.current = distance < 60;
    setShowEnd(distance > 80);
  }

  function goToEnd() {
    const area = scrollArea.current;
    if (!area) return;
    stickToBottom.current = true;
    area.scrollTo({ top: area.scrollHeight, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    setShowEnd(false);
  }

  return (
    <section className="assistant-widget" aria-label="UzHi Assistant">
      {open && (
        <div className="assistant-panel" role="dialog" aria-modal="false" aria-label="UzHi Assistant" onKeyDown={(event) => { if (event.key === "Escape") closeChat(); }}>
          <header>
            {view === "chat" && <button type="button" className="assistant-header-button" onClick={backToList} disabled={busy} aria-label="Suhbatlar ro‘yxatiga qaytish">←</button>}
            <div className="assistant-heading">
              <strong>{view === "chat" ? title : "UzHi Assistant"}</strong>
              <small>{view === "chat" ? "Shaxsiy suhbat" : "Suhbatlar tarixi"}</small>
            </div>
            {view === "chat" && conversationId && <button type="button" className="assistant-header-button" onClick={() => setConfirmId(conversationId)} disabled={busy} aria-label="Shu suhbatni o‘chirish">▤</button>}
            <button type="button" className="assistant-close" onClick={closeChat} aria-label="Assistantni yopish">×</button>
          </header>
          {error && <p className="assistant-error" role="alert">{error}</p>}
          {view === "list" ? (
            <div className="assistant-list">
              <button type="button" className="assistant-new" onClick={newChat}>＋ Yangi suhbat</button>
              {conversations.map((row) => (
                <div className="assistant-row" key={row.id}>
                  <button type="button" className="assistant-row-open" onClick={() => void selectChat(row)}>
                    <span>{row.title}</span>
                    <small>{new Date(row.updated_at).toLocaleDateString("uz-UZ")}</small>
                  </button>
                  <button type="button" className="assistant-row-delete" onClick={() => setConfirmId(row.id)} aria-label={`“${row.title}” suhbatini o‘chirish`}>×</button>
                  {confirmId === row.id && <div className="assistant-confirm" role="group" aria-label="O‘chirishni tasdiqlash">
                    <span>Suhbat va xabarlar butunlay o‘chiriladi.</span>
                    <button type="button" disabled={deleting} onClick={() => void deleteChat(row.id)}>Ha, o‘chirish</button>
                    <button type="button" disabled={deleting} onClick={() => setConfirmId(null)}>Bekor qilish</button>
                  </div>}
                </div>
              ))}
              {!listLoading && conversations.length === 0 && <p className="assistant-empty">Hozircha suhbat yo‘q. Yangi suhbat boshlang.</p>}
              {listLoading && <p className="assistant-empty" role="status">Yuklanmoqda…</p>}
              {nextOffset !== null && <button type="button" className="assistant-more" disabled={listLoading} onClick={() => void loadList(nextOffset)}>Yana yuklash</button>}
            </div>
          ) : (
            <>
              {confirmId === conversationId && conversationId && <div className="assistant-confirm assistant-confirm-top" role="group" aria-label="O‘chirishni tasdiqlash">
                <span>Suhbat va xabarlar butunlay o‘chiriladi.</span>
                <button type="button" disabled={deleting} onClick={() => void deleteChat(conversationId)}>Ha, o‘chirish</button>
                <button type="button" disabled={deleting} onClick={() => setConfirmId(null)}>Bekor qilish</button>
              </div>}
              <div className="assistant-chat-body">
                <div className="assistant-messages" ref={scrollArea} onScroll={onScroll} aria-live="polite">
                  {messages.map((item, index) => (
                    <div className={"assistant-message " + item.role} key={item.id ?? index}>
                      <p>{item.text}</p>
                      {item.links?.map((link) => (
                        <button type="button" className="assistant-link" key={link.href} onClick={() => { onNavigate(link.href); closeChat(); }}>
                          {link.label}
                        </button>
                      ))}
                    </div>
                  ))}
                  {chatLoading && <div className="assistant-message assistant" role="status"><p>Suhbat yuklanmoqda…</p></div>}
                  {busy && <div className="assistant-message assistant" role="status"><p>Javob tayyorlanmoqda…</p></div>}
                </div>
                {showEnd && <button type="button" className="assistant-to-end" onClick={goToEnd} aria-label="Suhbat oxiriga tushish" title="Suhbat oxiriga tushish">↓</button>}
              </div>
              <form onSubmit={send}>
                <label className="sr-only" htmlFor="assistant-question">Savolingiz</label>
                <input id="assistant-question" ref={input} value={value} onChange={(event) => setValue(event.target.value)} maxLength={1200} disabled={busy || deleting || chatLoading} placeholder="Savolingizni yozing…" />
                <button type="submit" disabled={busy || deleting || chatLoading || !value.trim()}>Yuborish</button>
              </form>
            </>
          )}
        </div>
      )}
      <button type="button" ref={launcher} className={"assistant-launcher" + (open ? " is-open" : "")} onClick={open ? closeChat : openChat} aria-expanded={open} aria-label={open ? "UzHi Assistantni yopish" : "UzHi Assistantni ochish"}>
        <span aria-hidden="true">✦</span> Yordamchi
      </button>
    </section>
  );
}
