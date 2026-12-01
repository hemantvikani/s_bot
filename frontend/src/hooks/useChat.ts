import { useCallback, useState } from "react";
import { ChatResponse, sendChatMessage } from "../api/client";

export interface ChatMessage {
  id: string;
  role: "user" | "bot";
  content: string;
  answered?: boolean;
  confidence?: number | null;
  next_action?: "answer" | "clarify" | "offer_incident";
  workflow_id?: string | null;
  requires_incident?: boolean;
}

function createMessageId() {
  return crypto.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export function useChat() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const sendMessage = useCallback(async (query: string) => {
    const trimmed = query.trim();
    if (!trimmed) {
      return;
    }

    const userMessage: ChatMessage = {
      id: createMessageId(),
      role: "user",
      content: trimmed,
    };

    setMessages((current) => [...current, userMessage]);
    setIsLoading(true);
    setError(null);

    try {
      const response: ChatResponse = await sendChatMessage(trimmed);
      const botMessage: ChatMessage = {
        id: createMessageId(),
        role: "bot",
        content: response.next_action === "offer_incident"
          ? response.incident_suggestion ?? response.message
          : response.next_action === "answer"
            ? response.response ?? response.message
            : response.message,
        answered: response.answered,
        next_action: response.next_action,
        workflow_id: response.workflow_id,
        requires_incident: response.next_action === "offer_incident",
      };
      setMessages((current) => [...current, botMessage]);
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Failed to reach the assistant.";
      setError(message);
      setMessages((current) => [
        ...current,
        {
          id: createMessageId(),
          role: "bot",
          content: "Sorry, I could not process your request right now.",
          answered: false,
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const clearMessages = useCallback(() => {
    setMessages([]);
    setError(null);
  }, []);

  return { messages, isLoading, error, sendMessage, clearMessages };
}
