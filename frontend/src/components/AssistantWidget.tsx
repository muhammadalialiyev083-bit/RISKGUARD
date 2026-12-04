import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api/client";

type Link = { label: string; href: string };
type ChatMessage = { role: "assistant" | "user"; text: string; links?: Link[] };
type Conversation = {
  id: string;
  title: string;
  updatedAt: string;
  messages: ChatMessage[];
};

const initial: ChatMessage = {
  role: "assistant",
  text: "Salom. Men UzHi Assistantman. BIA, RTO/RPO, risklar yoki rejalar haqida savol berishingiz mumkin.",
};
const MAX_CONVERSATIONS = 20;
const MAX_MESSAGES = 100;

function newConversation(): Conversation {
  const id =
    globalThis.crypto?.randomUUID?.() ||
    `${Date.now()}-${Math.random().toString(16).slice(2)}`;
  return {
    id,
    title: "Yangi suhbat",
    updatedAt: new Date().toISOString(),
    messages: [initial],
  };
}

function loadConversations(storageKey: string): Conversation[] {
  try {
    const stored = JSON.parse(localStorage.getItem(storageKey) || "[]");
    if (!Array.isArray(stored)) return [];
    return stored.flatMap((item): Conversation[] => {
      if (!item || typeof item.id !== "string" || !Array.isArray(item.messages))
        return [];
      const messages = item.messages.filter(
        (message: unknown): message is ChatMessage =>
          !!message &&
          typeof message === "object" &&
          "role" in message &&
          ((message as ChatMessage).role === "assistant" ||
            (message as ChatMessage).role === "user") &&
          "text" in message &&
          typeof (message as ChatMessage).text === "string",
      );
      if (!messages.length) return [];
      return [
        {
          id: item.id,
          title: typeof item.title === "string" ? item.title : "Suhbat",
          updatedAt:
            typeof item.updatedAt === "string" &&
            !Number.isNaN(new Date(item.updatedAt).getTime())
              ? item.updatedAt
              : new Date(0).toISOString(),
          messages: messages.slice(-MAX_MESSAGES),
        },
      ];
    }).slice(0, MAX_CONVERSATIONS);
  } catch {
    return [];
  }
}

function historyDate(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const today = new Date();
  if (
    date.getFullYear() === today.getFullYear() &&
    date.getMonth() === today.getMonth() &&
    date.getDate() === today.getDate()
  )
    return new Intl.DateTimeFormat("uz-UZ", {
      hour: "2-digit",
      minute: "2-digit",
    }).format(date);
  return `${String(date.getDate()).padStart(2, "0")}.${String(date.getMonth() + 1).padStart(2, "0")}`;
}

export function AssistantWidget({
  currentPage,
  historyScope,
  onNavigate,
}: {
  currentPage: string;
  historyScope: string;
  onNavigate: (href: string) => void;
}) {
  const storageKey = `uzhi-assistant-history:${historyScope}`;
  const initialHistory = useMemo(() => {
    const stored = loadConversations(storageKey);
    return stored.length ? stored : [newConversation()];
  }, [storageKey]);
  const [open, setOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(
    () => window.innerWidth > 720,
  );
  const [conversations, setConversations] =
    useState<Conversation[]>(initialHistory);
  const [activeId, setActiveId] = useState(initialHistory[0].id);
  const [value, setValue] = useState("");
  const [pendingConversationId, setPendingConversationId] = useState<
    string | null
  >(null);
  const [showScrollButton, setShowScrollButton] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const messagesElement = useRef<HTMLDivElement>(null);
  const pinnedToBottom = useRef(true);
  const activeConversation =
    conversations.find((item) => item.id === activeId) || conversations[0];
  const busy = pendingConversationId !== null;

  useEffect(() => {
    try {
      const compact = conversations
        .slice(0, MAX_CONVERSATIONS)
        .map((conversation) => ({
          ...conversation,
          messages: conversation.messages.slice(-MAX_MESSAGES),
        }));
      localStorage.setItem(storageKey, JSON.stringify(compact));
    } catch {
      // Assistant history is an optional browser convenience.
    }
  }, [conversations, storageKey]);

  function scrollToBottom(behavior: ScrollBehavior = "smooth") {
    const element = messagesElement.current;
    if (!element) return;
    pinnedToBottom.current = true;
    element.scrollTo({ top: element.scrollHeight, behavior });
    setShowScrollButton(false);
  }

  useEffect(() => {
    if (!open || !pinnedToBottom.current) return;
    requestAnimationFrame(() => scrollToBottom("auto"));
  }, [
    open,
    activeId,
    activeConversation?.messages.length,
    pendingConversationId,
  ]);

  function updateScrollState() {
    const element = messagesElement.current;
    if (!element) return;
    const distance =
      element.scrollHeight - element.scrollTop - element.clientHeight;
    pinnedToBottom.current = distance < 48;
    setShowScrollButton(distance >= 48);
  }

  function appendMessage(conversationId: string, message: ChatMessage) {
    setConversations((previous) => {
      const updated = previous.map((conversation) => {
        if (conversation.id !== conversationId) return conversation;
        const firstQuestion =
          message.role === "user" &&
          !conversation.messages.some((item) => item.role === "user");
        return {
          ...conversation,
          title: firstQuestion
            ? message.text.slice(0, 44)
            : conversation.title,
          updatedAt: new Date().toISOString(),
          messages: [...conversation.messages, message].slice(-MAX_MESSAGES),
        };
      });
      return updated.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
    });
  }

  function openChat() {
    setOpen(true);
    pinnedToBottom.current = true;
    requestAnimationFrame(() => input.current?.focus());
  }

  function startConversation() {
    const conversation = newConversation();
    setConversations((previous) =>
      [conversation, ...previous].slice(0, MAX_CONVERSATIONS),
    );
    setActiveId(conversation.id);
    setValue("");
    pinnedToBottom.current = true;
    if (window.innerWidth <= 540) setHistoryOpen(false);
    requestAnimationFrame(() => input.current?.focus());
  }

  function selectConversation(id: string) {
    setActiveId(id);
    setValue("");
    pinnedToBottom.current = true;
    if (window.innerWidth <= 540) setHistoryOpen(false);
  }

  async function send(event: FormEvent) {
    event.preventDefault();
    const message = value.trim();
    if (!message || busy || !activeConversation) return;
    const conversationId = activeConversation.id;
    appendMessage(conversationId, { role: "user", text: message });
    setValue("");
    setPendingConversationId(conversationId);
    pinnedToBottom.current = true;
    try {
      const result = await api.assistantMessage(message, currentPage);
      appendMessage(conversationId, {
        role: "assistant",
        text: result.answer,
        links: result.source_links,
      });
    } catch (error: any) {
      appendMessage(conversationId, {
        role: "assistant",
        text:
          error.message ||
          "Javob olinmadi. Keyinroq qayta urinib ko‘ring.",
      });
    } finally {
      setPendingConversationId(null);
      requestAnimationFrame(() => input.current?.focus());
    }
  }

  const orderedConversations = [...conversations].sort((a, b) =>
    b.updatedAt.localeCompare(a.updatedAt),
  );

  return (
    <section className="assistant-widget" aria-label="UzHi Assistant">
      {open && (
        <div
          className={`assistant-panel${historyOpen ? " history-visible" : ""}`}
          role="dialog"
          aria-modal="false"
          aria-label="UzHi Assistant suhbati"
        >
          <header>
            <div>
              <strong>UzHi Assistant</strong>
              <small>BIA, risklar va rejalar bo‘yicha yordam</small>
            </div>
            <div className="assistant-header-actions">
              <button
                type="button"
                className="assistant-history-toggle"
                onClick={() => setHistoryOpen((visible) => !visible)}
                aria-expanded={historyOpen}
                aria-label={historyOpen ? "Suhbatlar tarixini yopish" : "Suhbatlar tarixini ko‘rsatish"}
              >
                ☰
              </button>
              <button
                type="button"
                className="assistant-close"
                onClick={() => setOpen(false)}
                aria-label="Assistantni yopish"
              >
                ×
              </button>
            </div>
          </header>
          <div className="assistant-body">
            {historyOpen && (
              <aside
                className="assistant-history"
                aria-label="Suhbatlar tarixi"
              >
                <button
                  type="button"
                  className="assistant-new-chat"
                  onClick={startConversation}
                >
                  ＋ Yangi suhbat
                </button>
                <div className="assistant-history-list">
                  {orderedConversations.map((conversation) => (
                    <button
                      type="button"
                      className={`assistant-history-item${conversation.id === activeConversation?.id ? " active" : ""}`}
                      key={conversation.id}
                      onClick={() => selectConversation(conversation.id)}
                    >
                      <span>{conversation.title}</span>
                      <small>{historyDate(conversation.updatedAt)}</small>
                    </button>
                  ))}
                </div>
              </aside>
            )}
            <div className="assistant-chat">
              <div
                className="assistant-messages"
                ref={messagesElement}
                onScroll={updateScrollState}
                aria-live="polite"
              >
                {activeConversation?.messages.map((item, index) => (
                  <div
                    className={"assistant-message " + item.role}
                    key={`${activeConversation.id}-${index}`}
                  >
                    <p>{item.text}</p>
                    {item.links?.map((link) => (
                      <button
                        type="button"
                        className="assistant-link"
                        key={link.href}
                        onClick={() => {
                          onNavigate(link.href);
                          setOpen(false);
                        }}
                      >
                        {link.label}
                      </button>
                    ))}
                  </div>
                ))}
                {pendingConversationId === activeConversation?.id && (
                  <div className="assistant-message assistant">
                    <p>Javob tayyorlanmoqda…</p>
                  </div>
                )}
              </div>
              {showScrollButton && (
                <button
                  type="button"
                  className="assistant-scroll-bottom"
                  onClick={() => scrollToBottom()}
                  aria-label="Eng so‘nggi xabarga tushish"
                >
                  ↓
                </button>
              )}
              <form onSubmit={send}>
                <label className="sr-only" htmlFor="assistant-question">
                  Savolingiz
                </label>
                <input
                  id="assistant-question"
                  ref={input}
                  value={value}
                  onChange={(event) => setValue(event.target.value)}
                  maxLength={1200}
                  placeholder="Savolingizni yozing…"
                />
                <button type="submit" disabled={busy || !value.trim()}>
                  Yuborish
                </button>
              </form>
            </div>
          </div>
        </div>
      )}
      <button
        type="button"
        className="assistant-launcher"
        onClick={open ? () => setOpen(false) : openChat}
        aria-expanded={open}
        aria-label="UzHi Assistantni ochish"
      >
        <span aria-hidden="true">✦</span> Yordamchi
      </button>
    </section>
  );
}
