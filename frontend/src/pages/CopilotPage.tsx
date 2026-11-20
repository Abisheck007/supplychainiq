
import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  Bot,
  CheckCircle2,
  CircleAlert,
  MessageSquare,
  Send,
  Sparkles,
  User,
  Wrench,
} from "lucide-react";

import {
  getCopilotCapabilities,
  sendCopilotMessage,
  type CopilotAgent,
  type CopilotChatResponse,
} from "../services/api";

import "./copilot.css";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  agentName?: string;
  traceId?: string;
  toolCalls?: Array<{
    tool_name: string;
    arguments?: Record<string, unknown>;
  }>;
  error?: string | null;
}

const suggestions = [
  "Check the availability of product P1001",
  "Find supplier information",
  "Check inventory levels",
  "Help me understand supply chain risks",
];

export default function CopilotPage() {
  const [agents, setAgents] = useState<CopilotAgent[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loadingAgents, setLoadingAgents] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const loadCapabilities = useCallback(async () => {
    setLoadingAgents(true);
    setError("");

    try {
      const response = await getCopilotCapabilities();

      setAgents(
        (response.agents ?? []).filter((agent) => agent.available)
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load Copilot capabilities."
      );
    } finally {
      setLoadingAgents(false);
    }
  }, []);

  useEffect(() => {
    void loadCapabilities();
  }, [loadCapabilities]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "smooth",
    });
  }, [messages, sending]);

  const handleSend = async (messageText?: string) => {
    const message = (messageText ?? input).trim();

    if (!message || sending) return;

    const userMessage: ChatMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content: message,
    };

    setMessages((previous) => [...previous, userMessage]);
    setInput("");
    setSending(true);
    setError("");

    try {
      const response: CopilotChatResponse =
        await sendCopilotMessage(message);

      const assistantMessage: ChatMessage = {
        id: crypto.randomUUID(),
        role: "assistant",
        content:
          response.message ||
          response.data?.result?.message ||
          "The request was processed, but no response message was returned.",
        agentName: response.agent_name,
        traceId: response.trace_id,
        toolCalls: response.tool_calls ?? [],
        error: response.error,
      };

      setMessages((previous) => [
        ...previous,
        assistantMessage,
      ]);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to process your request."
      );
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void handleSend();
  };

  const formatToolArguments = (
    args?: Record<string, unknown>
  ) => {
    if (!args || Object.keys(args).length === 0) return "";

    return Object.entries(args)
      .map(([key, value]) => `${key}: ${
        typeof value === "object"
          ? JSON.stringify(value)
          : String(value)
      }`)
      .join(" · ");
  };

  return (
    <main className="copilot-page">
      <section className="copilot-heading">
        <div>
          <span className="copilot-eyebrow">
            <Sparkles size={14} />
            INTELLIGENT SUPPLY CHAIN ASSISTANT
          </span>

          <h1>AI Copilot</h1>

          <p>
            Ask questions, explore inventory, find suppliers
            and interact with your supply chain agents.
          </p>
        </div>

        <button
          className="copilot-refresh-button"
          onClick={() => void loadCapabilities()}
          disabled={loadingAgents}
        >
          <Activity size={16} />
          {loadingAgents ? "Refreshing..." : "Refresh agents"}
        </button>
      </section>

      {error && (
        <div className="copilot-alert" role="alert">
          <CircleAlert size={17} />
          {error}
        </div>
      )}

      <section className="copilot-workspace">
        <aside className="copilot-agent-panel">
          <div className="copilot-panel-heading">
            <h2>Available agents</h2>
            <span>{agents.length}</span>
          </div>

          {loadingAgents ? (
            <p className="copilot-muted">
              Loading available agents...
            </p>
          ) : agents.length === 0 ? (
            <p className="copilot-muted">
              No available agents were returned.
            </p>
          ) : (
            <div className="copilot-agent-list">
              {agents.map((agent) => (
                <div
                  className="copilot-agent-card"
                  key={agent.agent_name}
                >
                  <div className="copilot-agent-icon">
                    <Bot size={20} />
                  </div>

                  <div className="copilot-agent-info">
                    <strong>
                      {agent.agent_name.replaceAll("_", " ")}
                    </strong>

                    <p>{agent.description}</p>

                    <span className="copilot-agent-status">
                      <CheckCircle2 size={12} />
                      Available
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="copilot-agent-note">
            <Sparkles size={16} />
            <p>
              Your Copilot routes requests through the
              available supply chain agents.
            </p>
          </div>
        </aside>

        <section className="copilot-chat-panel">
          <div className="copilot-chat-header">
            <div className="copilot-chat-avatar">
              <Bot size={22} />
            </div>

            <div>
              <h2>SupplyChainIQ Assistant</h2>
              <span>
                <span className="copilot-online-dot" />
                Agent-powered assistant
              </span>
            </div>
          </div>

          <div className="copilot-messages">
            {messages.length === 0 ? (
              <div className="copilot-welcome">
                <div className="copilot-welcome-icon">
                  <Sparkles size={28} />
                </div>

                <h2>How can I help you today?</h2>

                <p>
                  Ask me anything about your supply chain
                  operations. I'll route your request to the
                  appropriate agent.
                </p>

                <div className="copilot-suggestions">
                  {suggestions.map((suggestion) => (
                    <button
                      key={suggestion}
                      onClick={() => void handleSend(suggestion)}
                      disabled={sending}
                    >
                      <MessageSquare size={15} />
                      {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((message) => (
                <article
                  className={`copilot-message copilot-message-${message.role}`}
                  key={message.id}
                >
                  <div className="copilot-message-avatar">
                    {message.role === "user" ? (
                      <User size={17} />
                    ) : (
                      <Bot size={17} />
                    )}
                  </div>

                  <div className="copilot-message-content">
                    <span className="copilot-message-author">
                      {message.role === "user"
                        ? "You"
                        : message.agentName || "AI Copilot"}
                    </span>

                    <p>{message.content}</p>

                    {message.error && (
                      <div className="copilot-message-error">
                        {message.error}
                      </div>
                    )}

                    {message.toolCalls &&
                      message.toolCalls.length > 0 && (
                        <div className="copilot-tool-calls">
                          <strong>
                            <Wrench size={14} />
                            Tools executed
                          </strong>

                          {message.toolCalls.map((tool, index) => (
                            <div key={`${tool.tool_name}-${index}`}>
                              <span>{tool.tool_name}</span>

                              {tool.arguments && (
                                <small>
                                  {formatToolArguments(tool.arguments)}
                                </small>
                              )}
                            </div>
                          ))}
                        </div>
                      )}

                    {message.traceId && (
                      <small className="copilot-trace-id">
                        Trace ID: {message.traceId}
                      </small>
                    )}
                  </div>
                </article>
              ))
            )}

            {sending && (
              <div className="copilot-thinking">
                <span />
                <span />
                <span />
                Processing your request...
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          <form
            className="copilot-input-area"
            onSubmit={handleSubmit}
          >
            <textarea
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Ask about inventory, suppliers, procurement..."
              rows={2}
              disabled={sending}
              onKeyDown={(event) => {
                if (
                  event.key === "Enter" &&
                  !event.shiftKey
                ) {
                  event.preventDefault();
                  void handleSend();
                }
              }}
            />

            <button
              type="submit"
              disabled={!input.trim() || sending}
              aria-label="Send message"
            >
              <Send size={18} />
            </button>
          </form>

          <p className="copilot-input-hint">
            Press Enter to send · Shift + Enter for a new line
          </p>
        </section>
      </section>
    </main>
  );
}
