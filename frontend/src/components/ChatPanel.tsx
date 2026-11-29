import { FormEvent, ReactNode, useEffect, useRef, useState } from "react";

import { ApiError } from "../api/client";
import { chatApi } from "../api/endpoints";
import type { ChatReply, DishCard } from "../api/types";
import { formatPrice } from "../lib/format";
import { Icon } from "./ui";

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  dishes: DishCard[];
  allergyWarnings: string[];
  isFallback?: boolean;
}

interface ChatPanelProps {
  title: string;
  placeholder: string;
  restaurantId: string | null;
  onReply?: (reply: ChatReply, prompt: string) => void;
  onDishClick?: (dish: DishCard) => void;
  renderDishAction?: (dish: DishCard) => ReactNode;
  showDishes?: boolean;
}

function withBold(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, index) =>
    part.startsWith("**") && part.endsWith("**") && part.length > 4 ? <strong key={index}>{part.slice(2, -2)}</strong> : part,
  );
}

export default function ChatPanel({
  title,
  placeholder,
  restaurantId,
  onReply,
  onDishClick,
  renderDishAction,
  showDishes = true,
}: ChatPanelProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    chatApi
      .current()
      .then((history) =>
        setMessages(
          history.messages.map((message) => ({
            role: message.role,
            content: message.content,
            dishes: message.dishes,
            allergyWarnings: message.allergy_warnings,
          })),
        ),
      )
      .catch(() => setMessages([]));
  }, []);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, isSending]);

  async function handleSend(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const content = draft.trim();
    if (!content || isSending) {
      return;
    }
    setDraft("");
    setError(null);
    setMessages((current) => [...current, { role: "user", content, dishes: [], allergyWarnings: [] }]);
    setIsSending(true);
    try {
      const reply = await chatApi.send(content, restaurantId);
      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          content: reply.reply,
          dishes: reply.dishes,
          allergyWarnings: reply.allergy_warnings,
          isFallback: reply.is_fallback,
        },
      ]);
      onReply?.(reply, content);
    } catch (sendError) {
      setError(sendError instanceof ApiError ? sendError.message : "تعذّر إرسال الرسالة.");
    } finally {
      setIsSending(false);
    }
  }

  async function handleNewChat() {
    setError(null);
    try {
      await chatApi.newChat();
      setMessages([]);
    } catch (newChatError) {
      setError(newChatError instanceof ApiError ? newChatError.message : "تعذّر بدء محادثة جديدة.");
    }
  }

  return (
    <section aria-label={title} className="bg-white rounded-lg shadow-lg flex flex-col h-full min-h-[28rem]">
      <header className="flex items-center justify-between gap-2 px-4 h-14 border-b border-gray-200">
        <h2 className="text-body font-bold text-gray-1000 flex items-center gap-2">
          <Icon name="fa-solid fa-comments" className="text-primary-400" /> {title}
        </h2>
        <button
          type="button"
          onClick={handleNewChat}
          className="h-8 px-3 rounded-lg text-caption-1 font-bold text-primary-400 hover:bg-primary-tint"
        >
          <Icon name="fa-solid fa-plus" /> محادثة جديدة
        </button>
      </header>

      <div ref={scrollRef} className="flex-1 overflow-y-auto p-4 flex flex-col gap-3">
        {messages.length === 0 && !isSending && (
          <p className="text-footnote text-gray-600 text-center my-auto">{placeholder}</p>
        )}
        {messages.map((message, index) => (
          <div key={index} className={`flex flex-col gap-2 ${message.role === "user" ? "items-start" : "items-end"}`}>
            <p
              className={`max-w-[90%] rounded-lg px-3 py-2 text-footnote whitespace-pre-line
                ${message.role === "user" ? "bg-primary-400 text-white" : "bg-gray-100 text-gray-1000"}
                ${message.isFallback ? "border border-warning-500" : ""}`}
            >
              {withBold(message.content)}
            </p>
            {message.allergyWarnings.map((warning) => (
              <p key={warning} className="max-w-[90%] rounded-lg bg-warning-400 text-warning-600 text-caption-1 px-3 py-1">
                <Icon name="fa-solid fa-triangle-exclamation" /> {warning}
              </p>
            ))}
            {showDishes && message.dishes.length > 0 && (
              <ul className="max-w-[90%] w-full flex flex-col gap-1">
                {message.dishes.map((dish) => (
                  <li key={dish.id} className="flex items-center gap-2 rounded-lg border border-gray-200 p-2">
                    <button
                      type="button"
                      onClick={() => onDishClick?.(dish)}
                      className="flex-1 min-w-0 flex items-center gap-2 text-start hover:opacity-80"
                    >
                      {dish.image_url && <img src={dish.image_url} alt="" className="w-10 h-10 rounded object-cover shrink-0" />}
                      <span className="flex-1 min-w-0">
                        <span className="block text-caption-1 font-bold text-gray-1000 truncate">{dish.name}</span>
                        <span className="block text-caption-1 font-bold text-primary-400">{formatPrice(dish.price, dish.currency)}</span>
                      </span>
                    </button>
                    {renderDishAction && <div className="w-28 shrink-0">{renderDishAction(dish)}</div>}
                  </li>
                ))}
              </ul>
            )}
          </div>
        ))}
        {isSending && (
          <p className="self-end rounded-lg bg-gray-100 text-gray-600 text-footnote px-3 py-2">
            <Icon name="fa-solid fa-ellipsis" className="animate-pulse" /> يكتب...
          </p>
        )}
      </div>

      {error && <p className="mx-4 mb-2 rounded-lg bg-negative-400 text-negative-500 text-caption-1 px-3 py-2">{error}</p>}

      <form onSubmit={handleSend} className="p-3 border-t border-gray-200 flex gap-2">
        <input
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder="اكتب رسالتك..."
          aria-label="رسالة"
          maxLength={2000}
          className="flex-1 h-10 p-2 rounded-lg border border-gray-500 text-footnote focus:outline-none focus:border-primary-400"
        />
        <button
          type="submit"
          disabled={isSending || !draft.trim()}
          aria-label="إرسال"
          className="h-10 w-10 rounded-lg bg-primary-400 text-white hover:bg-primary-500 disabled:bg-primary-200 transition-colors"
        >
          <Icon name="fa-solid fa-paper-plane" className="rtl:-scale-x-100" />
        </button>
      </form>
    </section>
  );
}
