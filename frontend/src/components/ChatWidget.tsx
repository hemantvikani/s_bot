import { FormEvent, KeyboardEvent as ReactKeyboardEvent, PointerEvent as ReactPointerEvent, useEffect, useRef, useState } from "react";
import { Send, X, ThumbsUp, ThumbsDown } from "lucide-react";
import { useChat } from "../hooks/useChat";
import { submitChatFeedback } from "../api/auth";
import {
  AgentWorkflowEventType,
  AgentWorkflowOutcome,
  recordWorkflowEvent,
  submitIncident,
} from "../api/client";
import { ChatMessage } from "./ChatMessage";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";
const TOUR_COMPLETED_KEY = "spsd_first_use_tour_completed";
const CHAT_PANEL_WIDTH_KEY = "spsd_chat_panel_width";
const CHAT_PANEL_HEIGHT_KEY = "spsd_chat_panel_height";
const MIN_CHAT_PANEL_WIDTH = 360;
const MAX_CHAT_PANEL_WIDTH = 800;
const MIN_CHAT_PANEL_HEIGHT = 320;
const MAX_CHAT_PANEL_HEIGHT = 900;
const INCIDENT_UI_PREVIEW =
  import.meta.env.DEV &&
  new URLSearchParams(window.location.search).get("incidentPreview") === "1";
const IMPACT_OPTIONS = [
  { label: "Extensive/Widespread", value: "1000" },
  { label: "Significant/Large", value: "2000" },
  { label: "Moderate/Limited", value: "3000" },
  { label: "Minor/Localized", value: "4000" },
];
const URGENCY_OPTIONS = [
  { label: "Critical", value: "1000" },
  { label: "High", value: "2000" },
  { label: "Medium", value: "3000" },
  { label: "Low", value: "4000" },
];

export function ChatWidget() {
  const [isOpen, setIsOpen] = useState(false);
  const [chatPanelWidth, setChatPanelWidth] = useState(() => {
    const savedWidth = Number(localStorage.getItem(CHAT_PANEL_WIDTH_KEY));
    return Number.isFinite(savedWidth) && savedWidth >= MIN_CHAT_PANEL_WIDTH
      ? Math.min(savedWidth, MAX_CHAT_PANEL_WIDTH)
      : 500;
  });
  const [chatPanelHeight, setChatPanelHeight] = useState(() => {
    const savedHeight = Number(localStorage.getItem(CHAT_PANEL_HEIGHT_KEY));
    return Number.isFinite(savedHeight) && savedHeight >= MIN_CHAT_PANEL_HEIGHT
      ? Math.min(savedHeight, MAX_CHAT_PANEL_HEIGHT)
      : 520;
  });
  const [isResizingChatPanel, setIsResizingChatPanel] = useState(false);
  const [isResizingChatPanelHeight, setIsResizingChatPanelHeight] = useState(false);
  const chatResizeStartRef = useRef<{ pointerX: number; width: number } | null>(null);
  const chatHeightResizeStartRef = useRef<{ pointerY: number; height: number } | null>(null);
  const [input, setInput] = useState("");
  const { messages, isLoading, error, sendMessage, clearMessages } = useChat();
  const [feedbackMessage, setFeedbackMessage] = useState<string | null>(null);
  const [feedbackLoading, setFeedbackLoading] = useState(false);
  const [showFeedbackComment, setShowFeedbackComment] = useState(false);
  const [feedbackComment, setFeedbackComment] = useState("");
  const [onboardingStep, setOnboardingStep] = useState<number | null>(null);
  const [incidentFlow, setIncidentFlow] = useState<null | "auth" | "collect" | "review">(null);
  const [incidentWorkflowId, setIncidentWorkflowId] = useState<string | null>(null);
  const [incidentOfferReason, setIncidentOfferReason] = useState<string | null>(null);
  const [dismissedIncidentMessageId, setDismissedIncidentMessageId] = useState<string | null>(null);
  const [incidentAuth, setIncidentAuth] = useState({
    username: "",
    password: "",
    error: "",
    loading: false,
  });
  const [incidentForm, setIncidentForm] = useState({
    First_Name: "",
    Last_Name: "",
    PNB_AffectedEndUserContactName: "",
    PNB_AffectedEndUserContactNumber: "",
    Description: "",
    Detailed_Decription: "",
    Impact: "4000",
    Urgency: "4000",
  });
  const [incidentFormError, setIncidentFormError] = useState<string | null>(null);
  const [incidentSubmitMessage, setIncidentSubmitMessage] = useState<string | null>(null);
  const [incidentSubmitting, setIncidentSubmitting] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const chatPanelRef = useRef<HTMLElement>(null);

  const resetIncidentFlow = () => {
    setIncidentFlow(null);
    setIncidentWorkflowId(null);
    setIncidentAuth({
      username: "",
      password: "",
      error: "",
      loading: false,
    });
    setIncidentForm({
      First_Name: "",
      Last_Name: "",
      PNB_AffectedEndUserContactName: "",
      PNB_AffectedEndUserContactNumber: "",
      Description: "",
      Detailed_Decription: "",
      Impact: "4000",
      Urgency: "4000",
    });
    setIncidentFormError(null);
    setIncidentSubmitMessage(null);
  };

  const openIncidentFlow = async (offerMessageId?: string) => {
    const offerIndex = offerMessageId
      ? messages.findIndex((message) => message.id === offerMessageId)
      : messages.length;
    let issueQuery = "";
    for (let index = offerIndex - 1; index >= 0; index -= 1) {
      if (messages[index].role === "user") {
        issueQuery = messages[index].content;
        break;
      }
    }
    const workflowId = offerMessageId
      ? messages.find((message) => message.id === offerMessageId)?.workflow_id ?? null
      : [...messages].reverse().find((message) => message.role === "bot")?.workflow_id ?? null;

    setIncidentWorkflowId(INCIDENT_UI_PREVIEW ? null : workflowId);
    if (workflowId && !INCIDENT_UI_PREVIEW) {
      try {
        await recordWorkflowEvent({
          workflow_id: workflowId,
          event_type: "incident_offer_accepted",
        });
      } catch (error) {
        console.error("Unable to record incident acceptance event", error);
      }
    }
    setIncidentForm({
      First_Name: "",
      Last_Name: "",
      PNB_AffectedEndUserContactName: "",
      PNB_AffectedEndUserContactNumber: "",
      Description: issueQuery,
      Detailed_Decription: issueQuery,
      Impact: "4000",
      Urgency: "4000",
    });
    setIncidentFormError(null);
    setIncidentSubmitMessage(null);
    setIncidentFlow("collect");
  };

  const recordIncidentEvent = (
    eventType: AgentWorkflowEventType,
    outcome?: AgentWorkflowOutcome,
  ) => {
    if (!incidentWorkflowId) {
      return;
    }

    void recordWorkflowEvent({
      workflow_id: incidentWorkflowId,
      event_type: eventType,
      outcome,
    }).catch((error) => console.error("Unable to record incident workflow event", error));
  };

  const handleNewChat = () => {
    clearMessages();
    setInput("");
    setFeedbackMessage(null);
    setShowFeedbackComment(false);
    setFeedbackComment("");
    setIncidentOfferReason(null);
    setDismissedIncidentMessageId(null);
    resetIncidentFlow();
  };

  const isIncidentAffirmation = (value: string) =>
    /^(?:yes|y|sure|raise(?: an)? incident|create(?: an)? incident|submit(?: an)? incident|open incident form)$/i.test(value.trim());
  const isIncidentDecline = /^(?:no|n|no thanks|not now|cancel)$/i;
  const isDissatisfaction = /\b(?:not satisfied|unsatisfied|did(?:n't| not) help|not helpful|still not working|did(?:n't| not) resolve|still unresolved|answer(?:'s| is) wrong)\b/i;

  useEffect(() => {
    if (isOpen) {
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
      inputRef.current?.focus();
    }
  }, [messages, isLoading, isOpen, incidentOfferReason, showFeedbackComment]);

  useEffect(() => {
    if (localStorage.getItem(TOUR_COMPLETED_KEY) !== "1") {
      setOnboardingStep(0);
    }
  }, []);

  useEffect(() => {
    localStorage.setItem(CHAT_PANEL_WIDTH_KEY, String(chatPanelWidth));
  }, [chatPanelWidth]);

  useEffect(() => {
    localStorage.setItem(CHAT_PANEL_HEIGHT_KEY, String(chatPanelHeight));
  }, [chatPanelHeight]);

  useEffect(() => {
    if (!isResizingChatPanel) {
      return;
    }

    const resizeChatPanel = (event: PointerEvent) => {
      const resizeStart = chatResizeStartRef.current;
      if (!resizeStart) {
        return;
      }

      const viewportMaxWidth = Math.min(MAX_CHAT_PANEL_WIDTH, window.innerWidth - 48);
      const minWidth = Math.min(MIN_CHAT_PANEL_WIDTH, viewportMaxWidth);
      const nextWidth = resizeStart.width + resizeStart.pointerX - event.clientX;
      setChatPanelWidth(Math.max(minWidth, Math.min(nextWidth, viewportMaxWidth)));
    };
    const stopResizingChatPanel = () => {
      chatResizeStartRef.current = null;
      setIsResizingChatPanel(false);
    };

    window.addEventListener("pointermove", resizeChatPanel);
    window.addEventListener("pointerup", stopResizingChatPanel);
    window.addEventListener("pointercancel", stopResizingChatPanel);
    return () => {
      window.removeEventListener("pointermove", resizeChatPanel);
      window.removeEventListener("pointerup", stopResizingChatPanel);
      window.removeEventListener("pointercancel", stopResizingChatPanel);
    };
  }, [isResizingChatPanel]);

  useEffect(() => {
    if (!isResizingChatPanelHeight) {
      return;
    }

    const resizeChatPanelHeight = (event: PointerEvent) => {
      const resizeStart = chatHeightResizeStartRef.current;
      if (!resizeStart) {
        return;
      }

      const viewportMaxHeight = Math.min(MAX_CHAT_PANEL_HEIGHT, window.innerHeight - 120);
      const minHeight = Math.min(MIN_CHAT_PANEL_HEIGHT, viewportMaxHeight);
      const nextHeight = resizeStart.height + resizeStart.pointerY - event.clientY;
      setChatPanelHeight(Math.max(minHeight, Math.min(nextHeight, viewportMaxHeight)));
    };
    const stopResizingChatPanelHeight = () => {
      chatHeightResizeStartRef.current = null;
      setIsResizingChatPanelHeight(false);
    };

    window.addEventListener("pointermove", resizeChatPanelHeight);
    window.addEventListener("pointerup", stopResizingChatPanelHeight);
    window.addEventListener("pointercancel", stopResizingChatPanelHeight);
    return () => {
      window.removeEventListener("pointermove", resizeChatPanelHeight);
      window.removeEventListener("pointerup", stopResizingChatPanelHeight);
      window.removeEventListener("pointercancel", stopResizingChatPanelHeight);
    };
  }, [isResizingChatPanelHeight]);

  const startChatPanelResize = (event: ReactPointerEvent<HTMLDivElement>) => {
    event.preventDefault();
    chatResizeStartRef.current = {
      pointerX: event.clientX,
      width: chatPanelWidth,
    };
    setIsResizingChatPanel(true);
  };

  const startChatPanelHeightResize = (event: ReactPointerEvent<HTMLDivElement>) => {
    event.preventDefault();
    chatHeightResizeStartRef.current = {
      pointerY: event.clientY,
      height: chatPanelHeight,
    };
    setIsResizingChatPanelHeight(true);
  };

  const resizeChatPanelWithKeyboard = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") {
      return;
    }
    event.preventDefault();
    const direction = event.key === "ArrowLeft" ? 1 : -1;
    const viewportMaxWidth = Math.min(MAX_CHAT_PANEL_WIDTH, window.innerWidth - 48);
    const minWidth = Math.min(MIN_CHAT_PANEL_WIDTH, viewportMaxWidth);
    setChatPanelWidth((width) =>
      Math.max(minWidth, Math.min(width + direction * 20, viewportMaxWidth))
    );
  };

  const resizeChatPanelHeightWithKeyboard = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "ArrowUp" && event.key !== "ArrowDown") {
      return;
    }
    event.preventDefault();
    const direction = event.key === "ArrowUp" ? 1 : -1;
    const viewportMaxHeight = Math.min(MAX_CHAT_PANEL_HEIGHT, window.innerHeight - 120);
    const minHeight = Math.min(MIN_CHAT_PANEL_HEIGHT, viewportMaxHeight);
    setChatPanelHeight((height) =>
      Math.max(minHeight, Math.min(height + direction * 20, viewportMaxHeight))
    );
  };

  const finishOnboarding = () => {
    localStorage.setItem(TOUR_COMPLETED_KEY, "1");
    setOnboardingStep(null);
  };

  const openChatFromTour = () => {
    setIsOpen(true);
    setOnboardingStep(1);
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!input.trim() || isLoading) {
      return;
    }

    const value = input.trim();
    setInput("");
    setFeedbackMessage(null);

    const lastMessage = messages[messages.length - 1];
    const isIncidentConfirmation = isIncidentAffirmation(value);
    const hasIncidentOffer = Boolean(
      lastMessage?.role === "bot" &&
      lastMessage.next_action === "offer_incident" &&
      lastMessage.id !== dismissedIncidentMessageId,
    );

    if (incidentFlow === null && hasIncidentOffer) {
      if (isIncidentConfirmation) {
        await openIncidentFlow(lastMessage.id);
        return;
      }
      if (isIncidentDecline.test(value)) {
        const workflowId = lastMessage.workflow_id;
        if (workflowId) {
          void recordWorkflowEvent({
            workflow_id: workflowId,
            event_type: "incident_offer_declined",
          }).catch((error) => console.error("Unable to record incident decline event", error));
        }
        setDismissedIncidentMessageId(lastMessage.id);
        return;
      }
    }

    if (incidentFlow !== null) {
      return;
    }

    if (incidentOfferReason && isIncidentConfirmation) {
      setIncidentOfferReason(null);
      await openIncidentFlow();
      return;
    }

    if (incidentOfferReason && isIncidentDecline.test(value)) {
      setIncidentOfferReason(null);
      return;
    }

    if (lastMessage?.role === "bot" && lastMessage.answered && isDissatisfaction.test(value)) {
      setIncidentOfferReason("Sorry the answer did not resolve your concern. Would you like to raise a BMC incident?");
      return;
    }

    setIncidentOfferReason(null);
    if (hasIncidentOffer && lastMessage) {
      setDismissedIncidentMessageId(lastMessage.id);
    }
    await sendMessage(value);
  };

  const handleFeedback = async (isPositive: boolean, comment?: string) => {
    if (feedbackLoading) {
      return;
    }

    setFeedbackLoading(true);
    setFeedbackMessage(null);

    try {
      await submitChatFeedback({
        is_positive: isPositive,
        comment: comment?.trim() || null,
      });
      setShowFeedbackComment(false);
      setFeedbackComment("");
      setFeedbackMessage(isPositive ? "Thanks! We appreciate your positive feedback." : "Thanks! We will use this feedback to improve the bot.");
      if (!isPositive) {
        setIncidentOfferReason("Sorry the answer did not resolve your concern. Would you like to raise a BMC incident?");
      }
    } catch (error) {
      setFeedbackMessage("Unable to send feedback. Please try again.");
      console.error("Feedback error", error);
    } finally {
      setFeedbackLoading(false);
    }
  };

  const handleIncidentAuth = async () => {
    const username = incidentAuth.username.trim();
    const password = incidentAuth.password;

    if (!username || !password) {
      setIncidentAuth((current) => ({
        ...current,
        error: "Username and password are required.",
      }));
      return;
    }

    setIncidentAuth((current) => ({
      ...current,
      loading: true,
      error: "",
    }));

    try {
      const response = await fetch(`${API_BASE}/api/bmc/login`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          username,
          password,
        }),
      });

      const rawText = await response.text();
      let token = "";

      if (rawText) {
        try {
          const parsed = JSON.parse(rawText);
          token = parsed.token || parsed.access_token || parsed.jwt || parsed.AR_JWT || "";
        } catch {
          token = rawText.trim();
        }
      }

      if (!response.ok || !token) {
        throw new Error("Incorrect username or password");
      }

      localStorage.setItem("bmc_incident_token", token);
      localStorage.setItem("bmc_incident_username", username);
      recordIncidentEvent("incident_bmc_auth_succeeded", "authenticated");
      setIncidentAuth({
        username: "",
        password: "",
        error: "",
        loading: false,
      });
      setIncidentFlow("collect");
    } catch (error) {
      setIncidentAuth((current) => ({
        ...current,
        loading: false,
        error: error instanceof Error ? error.message : "Incorrect username or password",
      }));
      recordIncidentEvent("incident_bmc_auth_failed", "authentication_failed");
      console.error("Incident auth error", error);
    }
  };

  const handleIncidentSubmit = async () => {
    if (incidentSubmitting || incidentFlow !== "review") {
      return;
    }

    if (INCIDENT_UI_PREVIEW) {
      setIncidentSubmitMessage("UI preview mode is active. Incident submission is disabled.");
      return;
    }

    setIncidentSubmitting(true);
    setIncidentSubmitMessage(null);

    try {
      if (!incidentWorkflowId) {
        throw new Error("Unable to verify this incident workflow. Start the incident request again.");
      }
      await recordWorkflowEvent({
        workflow_id: incidentWorkflowId,
        event_type: "incident_submission_confirmed",
        outcome: "confirmed",
      });

      const payload = {
        workflow_id: incidentWorkflowId,
        values: {
          First_Name: incidentForm.First_Name,
          Last_Name: incidentForm.Last_Name,
          Login_ID: (localStorage.getItem("bmc_incident_username") || incidentAuth.username || "").trim(),
          PNB_AffectedEndUserContactName: incidentForm.PNB_AffectedEndUserContactName,
          PNB_AffectedEndUserContactNumber: incidentForm.PNB_AffectedEndUserContactNumber,
          Description: incidentForm.Description.trim(),
          Detailed_Decription: incidentForm.Detailed_Decription.trim(),
          Impact: incidentForm.Impact,
          Urgency: incidentForm.Urgency,
          Status: "Assigned",
          "Reported Source": "Chat",
          Service_Type: "1",
          z1D_Action: "CREATE",
          Flag_Create_Request: "No",
        },
      };

      const result = await submitIncident(payload);
      setIncidentSubmitMessage(
        result.incident_id
          ? `${result.message || "Incident submitted successfully."} (ID: ${result.incident_id})`
          : result.message || "Incident submitted successfully."
      );
      setIncidentFlow(null);
      setIncidentForm({
        First_Name: "",
        Last_Name: "",
        PNB_AffectedEndUserContactName: "",
        PNB_AffectedEndUserContactNumber: "",
        Description: "",
        Detailed_Decription: "",
        Impact: "4000",
        Urgency: "4000",
      });
    } catch (error) {
      console.error("Incident submission error", error);
      setIncidentSubmitMessage(error instanceof Error ? error.message : "Unable to submit the incident right now. Please try again.");
    } finally {
      setIncidentSubmitting(false);
    }
  };

  const handleReviewIncident = () => {
    if (!incidentForm.Description.trim() || !incidentForm.Detailed_Decription.trim()) {
      setIncidentFormError("Enter an issue summary and detailed description before reviewing the incident.");
      return;
    }

    const contactNumber = incidentForm.PNB_AffectedEndUserContactNumber.trim();
    if (contactNumber && !/^\d{10}$/.test(contactNumber)) {
      setIncidentFormError("Contact number must contain exactly 10 digits.");
      return;
    }

    setIncidentFormError(null);
    recordIncidentEvent("incident_details_reviewed", "reviewed");
    setIncidentFlow("review");
  };

  return (
    <>
      <button
        type="button"
        className={`chat-fab${onboardingStep === 0 ? " tour-highlighted" : ""}`}
        aria-label={isOpen ? "Close assistant" : "Open assistant"}
        onClick={() => {
          if (onboardingStep === 0) {
            openChatFromTour();
          } else {
            setIsOpen((open) => !open);
          }
        }}
      >
        {isOpen ? (
          <X size={24} />
        ) : (
          <span className="chat-fab-image-wrap" aria-hidden="true">
            <svg
              className="chat-fab-svg"
              viewBox="0 0 1200 1200"
              preserveAspectRatio="xMidYMid meet"
              xmlns="http://www.w3.org/2000/svg"
              role="img"
              aria-hidden="true"
            >
              <defs>
                <clipPath id="siaa-head-clip">
                  <polygon points="250,40 950,40 950,420 250,420" />
                </clipPath>
              </defs>

              <image href="/images/siaa-new-icon.png" x="0" y="0" width="1200" height="1200" className="chat-fab-base" />

              <g className="chat-fab-head-group" clipPath="url(#siaa-head-clip)">
                <image href="/images/siaa-new-icon.png" x="0" y="0" width="1200" height="1200" className="chat-fab-head" />
              </g>
            </svg>
          </span>
        )}
      </button>

      {isOpen && (
        <section
          ref={chatPanelRef}
          className={`chat-panel${onboardingStep === 1 ? " tour-highlighted" : ""}`}
          aria-label="Support assistant"
          style={{
            width: `${chatPanelWidth}px`,
            maxWidth: "calc(100vw - 24px)",
            height: `${chatPanelHeight}px`,
            maxHeight: "calc(100vh - 120px)",
          }}
        >
          <div
            className="chat-resize-handle"
            role="separator"
            aria-orientation="vertical"
            aria-label="Resize chat panel"
            tabIndex={0}
            onPointerDown={startChatPanelResize}
            onKeyDown={resizeChatPanelWithKeyboard}
          />
          <div
            className="chat-resize-handle chat-resize-handle--vertical"
            role="separator"
            aria-orientation="horizontal"
            aria-label="Resize chat panel height"
            tabIndex={0}
            onPointerDown={startChatPanelHeightResize}
            onKeyDown={resizeChatPanelHeightWithKeyboard}
          />
          <header className="chat-header chat-header--pnb">
            <div>
              <h2>SIAA</h2>
              <p>Trusted PNB support assistant</p>
            </div>
            <div className="chat-header-actions">
              <button
                type="button"
                className="icon-button icon-button--pnb chat-new-button"
                aria-label="Start a new chat"
                onClick={handleNewChat}
                disabled={isLoading || feedbackLoading || incidentAuth.loading || incidentSubmitting}
              >
                New Chat
              </button>
              <button
                type="button"
                className="icon-button icon-button--pnb"
                aria-label="Close chat"
                onClick={() => setIsOpen(false)}
              >
                <X size={18} />
              </button>
            </div>
          </header>

          <div className="chat-messages">
            {messages.length === 0 && (
              <div className="chat-empty">
                <p>Hi! Ask a question on routine banking issues.</p>
              </div>
            )}
            {messages.map((message) => (
              <div key={message.id}>
                <ChatMessage
                  role={message.role}
                  content={message.content}
                  answered={message.answered}
                />
                {message.role === "bot" &&
                  message.next_action === "offer_incident" &&
                  message.id !== dismissedIncidentMessageId && (
                    <div className="chat-incident-offer">
                      <button
                        type="button"
                        className="feedback-button feedback-button--positive"
                        onClick={() => void openIncidentFlow(message.id)}
                      >
                        Raise incident
                      </button>
                      <button
                        type="button"
                        className="feedback-button"
                        onClick={() => {
                          if (message.workflow_id) {
                            void recordWorkflowEvent({
                              workflow_id: message.workflow_id,
                              event_type: "incident_offer_declined",
                            }).catch((error) => console.error("Unable to record incident decline event", error));
                          }
                          setDismissedIncidentMessageId(message.id);
                        }}
                      >
                        No thanks
                      </button>
                    </div>
                  )}
              </div>
            ))}
            {isLoading && (
              <div className="typing-indicator" aria-live="polite">
                <span />
                <span />
                <span />
              </div>
            )}
            {incidentFlow === "auth" && (
              <div className="chat-message">
                <div className="message-bubble bot">
                  <div className="chat-incident-form">
                    <div className="incident-form-header">
                      <h3>Incident authentication</h3>
                      <p>Please sign in with your BMC credentials before submitting the incident.</p>
                    </div>

                    <div className="incident-form-grid">
                      <label className="incident-field incident-field--full">
                        <span>Username</span>
                        <input
                          value={incidentAuth.username}
                          onChange={(e) => setIncidentAuth((current) => ({ ...current, username: e.target.value }))}
                          placeholder="Enter username"
                        />
                      </label>

                      <label className="incident-field incident-field--full">
                        <span>Password</span>
                        <input
                          type="password"
                          value={incidentAuth.password}
                          onChange={(e) => setIncidentAuth((current) => ({ ...current, password: e.target.value }))}
                          placeholder="Enter password"
                        />
                      </label>
                    </div>

                    {incidentAuth.error && <p className="chat-error" role="alert">{incidentAuth.error}</p>}

                    <button type="button" className="feedback-button feedback-button--positive incident-submit-button" onClick={handleIncidentAuth} disabled={incidentAuth.loading}>
                      {incidentAuth.loading ? "Authenticating..." : "Authenticate"}
                    </button>
                    <button
                      type="button"
                      className="feedback-button incident-submit-button"
                      onClick={resetIncidentFlow}
                      disabled={incidentAuth.loading}
                    >
                      Back to chat
                    </button>
                  </div>
                </div>
              </div>
            )}

            {incidentFlow === "collect" && (
              <div className="chat-message">
                <div className="message-bubble bot">
                  <div className="chat-incident-form">
                    <div className="incident-form-header">
                      <h3>Raise incident</h3>
                      <p>Your question is included as the issue description. Complete the other details, then review before submitting.</p>
                      {INCIDENT_UI_PREVIEW && <p role="status">UI preview mode: authentication and submission are disabled.</p>}
                    </div>

                    <div className="incident-form-grid">
                      <label className="incident-field incident-field--full">
                        <span>Issue summary * (from your question; editable)</span>
                        <input
                          required
                          value={incidentForm.Description}
                          onChange={(e) => setIncidentForm((current) => ({ ...current, Description: e.target.value }))}
                          placeholder="Summarize the issue"
                        />
                      </label>

                      <label className="incident-field incident-field--full">
                        <span>Detailed issue description * (from your question; editable)</span>
                        <textarea
                          required
                          rows={4}
                          value={incidentForm.Detailed_Decription}
                          onChange={(e) => setIncidentForm((current) => ({ ...current, Detailed_Decription: e.target.value }))}
                          placeholder="Describe the issue and its impact"
                        />
                      </label>

                      <label className="incident-field">
                        <span>First Name</span>
                        <input value={incidentForm.First_Name} onChange={(e) => setIncidentForm((current) => ({ ...current, First_Name: e.target.value }))} placeholder="Enter first name" />
                      </label>

                      <label className="incident-field">
                        <span>Last Name</span>
                        <input value={incidentForm.Last_Name} onChange={(e) => setIncidentForm((current) => ({ ...current, Last_Name: e.target.value }))} placeholder="Enter last name" />
                      </label>

                      <label className="incident-field">
                        <span>Impact</span>
                        <select
                          value={incidentForm.Impact}
                          onChange={(e) => setIncidentForm((current) => ({ ...current, Impact: e.target.value }))}
                        >
                          {IMPACT_OPTIONS.map((option) => (
                            <option key={option.value} value={option.value}>{option.label}</option>
                          ))}
                        </select>
                      </label>

                      <label className="incident-field">
                        <span>Urgency</span>
                        <select
                          value={incidentForm.Urgency}
                          onChange={(e) => setIncidentForm((current) => ({ ...current, Urgency: e.target.value }))}
                        >
                          {URGENCY_OPTIONS.map((option) => (
                            <option key={option.value} value={option.value}>{option.label}</option>
                          ))}
                        </select>
                      </label>

                      <label className="incident-field">
                        <span>Affected end user name</span>
                        <input value={incidentForm.PNB_AffectedEndUserContactName} onChange={(e) => setIncidentForm((current) => ({ ...current, PNB_AffectedEndUserContactName: e.target.value }))} placeholder="End user name" />
                      </label>

                      <label className="incident-field">
                        <span>Contact number</span>
                        <input type="tel" inputMode="numeric" value={incidentForm.PNB_AffectedEndUserContactNumber} onChange={(e) => setIncidentForm((current) => ({ ...current, PNB_AffectedEndUserContactNumber: e.target.value }))} placeholder="End user contact" />
                      </label>

                    </div>

                    {incidentFormError && <p className="chat-error" role="alert">{incidentFormError}</p>}

                    <button type="button" className="feedback-button feedback-button--positive incident-submit-button" onClick={handleReviewIncident}>
                      Review incident
                    </button>
                    <button
                      type="button"
                      className="feedback-button incident-submit-button"
                      onClick={resetIncidentFlow}
                      disabled={incidentSubmitting}
                    >
                      Back to chat
                    </button>
                  </div>
                </div>
              </div>
            )}
            {incidentFlow === "review" && (
              <div className="chat-message">
                <div className="message-bubble bot">
                  <div className="chat-incident-form">
                    <div className="incident-form-header">
                      <h3>Review incident details</h3>
                      <p>These details are from the form you completed. Confirm only if they are correct.</p>
                    </div>

                    <div className="incident-review">
                      <p><strong>Issue summary</strong><br />{incidentForm.Description}</p>
                      <p><strong>Detailed issue description</strong><br />{incidentForm.Detailed_Decription}</p>
                      <p><strong>First name</strong><br />{incidentForm.First_Name || "Not provided"}</p>
                      <p><strong>Last name</strong><br />{incidentForm.Last_Name || "Not provided"}</p>
                      <p><strong>Impact</strong><br />{IMPACT_OPTIONS.find((option) => option.value === incidentForm.Impact)?.label}</p>
                      <p><strong>Urgency</strong><br />{URGENCY_OPTIONS.find((option) => option.value === incidentForm.Urgency)?.label}</p>
                      <p><strong>Affected end user</strong><br />{incidentForm.PNB_AffectedEndUserContactName || "Not provided"}</p>
                      <p><strong>Contact number</strong><br />{incidentForm.PNB_AffectedEndUserContactNumber || "Not provided"}</p>
                    </div>

                    {incidentSubmitMessage && <p className="chat-error" role="alert">{incidentSubmitMessage}</p>}

                    <button
                      type="button"
                      className="feedback-button feedback-button--positive incident-submit-button"
                      onClick={() => void handleIncidentSubmit()}
                      disabled={incidentSubmitting || INCIDENT_UI_PREVIEW}
                    >
                      {INCIDENT_UI_PREVIEW
                        ? "Submission disabled in UI preview"
                        : incidentSubmitting
                          ? "Submitting..."
                          : "Confirm and submit to BMC"}
                    </button>
                    <button
                      type="button"
                      className="feedback-button incident-submit-button"
                      onClick={() => setIncidentFlow("collect")}
                      disabled={incidentSubmitting}
                    >
                      Edit details
                    </button>
                    <button
                      type="button"
                      className="feedback-button incident-submit-button"
                      onClick={resetIncidentFlow}
                      disabled={incidentSubmitting}
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              </div>
            )}
            {incidentSubmitMessage && <p className="feedback-message">{incidentSubmitMessage}</p>}
            {incidentOfferReason && (
              <div className="chat-incident-offer">
                <p>{incidentOfferReason}</p>
                <button
                  type="button"
                  className="feedback-button feedback-button--positive"
                  onClick={() => {
                    setIncidentOfferReason(null);
                    void openIncidentFlow();
                  }}
                >
                  Raise incident
                </button>
                <button
                  type="button"
                  className="feedback-button"
                  onClick={() => setIncidentOfferReason(null)}
                >
                  No thanks
                </button>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {messages.some((message) => message.role === "bot") && (
            <>
              <div className="chat-feedback-row">
                <p>Was this helpful?</p>
                <button
                  type="button"
                  className="feedback-button feedback-button--positive"
                  disabled={feedbackLoading || showFeedbackComment}
                  onClick={() => handleFeedback(true)}
                >
                  <ThumbsUp size={16} /> Yes
                </button>
                <button
                  type="button"
                  className="feedback-button feedback-button--negative"
                  disabled={feedbackLoading || showFeedbackComment}
                  onClick={() => {
                    setFeedbackMessage(null);
                    setShowFeedbackComment(true);
                  }}
                >
                  <ThumbsDown size={16} /> No
                </button>
              </div>
              {showFeedbackComment && (
                <div className="chat-feedback-comment">
                  <label htmlFor="chat-feedback-comment">
                    Sorry this wasn’t helpful. What could we improve? (optional)
                  </label>
                  <textarea
                    id="chat-feedback-comment"
                    value={feedbackComment}
                    onChange={(event) => setFeedbackComment(event.target.value)}
                    placeholder="Add a comment (optional)"
                    maxLength={2000}
                    rows={3}
                    disabled={feedbackLoading}
                  />
                  <div className="chat-feedback-comment-actions">
                    <button
                      type="button"
                      className="feedback-button feedback-button--positive"
                      disabled={feedbackLoading}
                      onClick={() => handleFeedback(false, feedbackComment)}
                    >
                      {feedbackLoading ? "Sending..." : "Send feedback"}
                    </button>
                    <button
                      type="button"
                      className="feedback-button"
                      disabled={feedbackLoading}
                      onClick={() => handleFeedback(false)}
                    >
                      Skip comment
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
          {error && <p className="chat-error" role="alert">{error}</p>}
          {feedbackMessage && <p className="feedback-message">{feedbackMessage}</p>}
          <form className="chat-input-row" onSubmit={handleSubmit}>
            <input
              ref={inputRef}
              type="text"
              value={input}
              placeholder={incidentFlow ? "Incident workflow in progress..." : "Type your question..."}
              onChange={(event) => setInput(event.target.value)}
              disabled={isLoading || incidentFlow !== null}
            />
            <button type="submit" disabled={isLoading || incidentFlow !== null || !input.trim()}>
              <Send size={18} />
            </button>
          </form>
        </section>
      )}
      {onboardingStep !== null && (
        <>
          <div className="onboarding-backdrop" aria-hidden="true" />
          <section className="onboarding-card" role="dialog" aria-modal="true" aria-labelledby="onboarding-title">
            <p className="onboarding-step">SIAA QUICK TOUR · {onboardingStep + 1} OF 2</p>
            <h2 id="onboarding-title">
              {onboardingStep === 0 ? "Meet your assistant" : "Ask and get help"}
            </h2>
            <p>
              {onboardingStep === 0
                ? "The SIAA assistant is the icon in the bottom-right corner. Select it to open your chat."
                : "Type your banking question in plain language and send it. After a reply, use Yes or No to give feedback. If offered, choose Raise incident to continue with a BMC request."}
            </p>
            <div className="onboarding-actions">
              <button type="button" className="onboarding-skip" onClick={finishOnboarding}>
                Skip tour
              </button>
              {onboardingStep === 1 && (
                <button
                  type="button"
                  className="onboarding-back"
                  onClick={() => {
                    setIsOpen(false);
                    setOnboardingStep(0);
                  }}
                >
                  Back
                </button>
              )}
              <button
                type="button"
                className="onboarding-next"
                onClick={onboardingStep === 0 ? openChatFromTour : finishOnboarding}
              >
                {onboardingStep === 0 ? "Next" : "Finish"}
              </button>
            </div>
          </section>
        </>
      )}
    </>
  );
}
