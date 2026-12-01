interface ChatMessageProps {
  role: "user" | "bot";
  content: string;
  answered?: boolean;
  requires_incident?: boolean;
}

export function ChatMessage({
  role,
  content,
}: ChatMessageProps) {
  const isUser = role === "user";

  return (
    <div className={`message-row ${isUser ? "user" : "bot"}`}>
      <div className={`message-bubble ${isUser ? "user" : "bot"}`}>
        <p>{content}</p>
      </div>
    </div>
  );
}
