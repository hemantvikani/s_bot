import { useEffect, useState } from "react";
import { ChatWidget } from "./components/ChatWidget";
import { AuthPage } from "./components/AuthPage";
import { DashboardInsights } from "./components/DashboardInsights";
import { AgentObservability } from "./components/AgentObservability";
import AdminUsers from "./components/AdminUsers";
import { fetchAppConfig } from "./api/client";
import { getCurrentUser, logoutUser } from "./api/auth";
import "./App.css";

export default function App() {
  const appName = "SIAA";
  const [token, setToken] = useState<string | null>(null);
  const [username, setUsername] = useState<string | null>(null);
  const [showAdmin, setShowAdmin] = useState(false);
  const [viewMode, setViewMode] = useState<"bot" | "admin">("bot");
  const [agentObservabilityEnabled, setAgentObservabilityEnabled] = useState(false);

  useEffect(() => {
    let isMounted = true;
    fetchAppConfig()
      .then((config) => {
        if (isMounted) {
          setAgentObservabilityEnabled(config.agent_observability_enabled);
        }
      })
      .catch((error) => {
        console.error("Unable to load application configuration", error);
      });

    return () => {
      isMounted = false;
    };
  }, []);

  useEffect(() => {
    const storedToken = localStorage.getItem("spsd_token");
    const storedUsername = localStorage.getItem("spsd_username");
    const storedIsAdmin = localStorage.getItem("spsd_is_admin");
    if (storedToken) {
      setToken(storedToken);
    }
    if (storedUsername) {
      setUsername(storedUsername);
    }
    if (storedIsAdmin === "1") setShowAdmin(true);
  }, []);

  useEffect(() => {
    const fetchProfile = async () => {
      if (!token) {
        return;
      }

      try {
        const profile = await getCurrentUser();
        const isAdmin = Boolean((profile as any).is_admin);
        setUsername(profile.username);
        setShowAdmin(isAdmin);
        setViewMode(isAdmin ? "bot" : "bot");
        localStorage.setItem("spsd_username", profile.username);
        localStorage.setItem("spsd_is_admin", isAdmin ? "1" : "0");
      } catch (error) {
        setToken(null);
        setUsername(null);
        setShowAdmin(false);
        localStorage.removeItem("spsd_token");
        localStorage.removeItem("spsd_username");
        localStorage.removeItem("spsd_is_admin");
      }
    };

    fetchProfile();
  }, [token]);

  const handleAuthenticated = (authToken: string, loggedInUsername: string) => {
    setToken(authToken);
    setUsername(loggedInUsername);
    setShowAdmin(false);
    setViewMode("bot");
    localStorage.setItem("spsd_token", authToken);
    localStorage.setItem("spsd_username", loggedInUsername);
    localStorage.setItem("spsd_is_admin", "0");
  };

  const handleSignOut = async () => {
    try {
      await logoutUser();
    } catch (error) {
      console.error("Logout failed", error);
    }

    setToken(null);
    setUsername(null);
    setViewMode("bot");
    localStorage.removeItem("spsd_token");
    localStorage.removeItem("spsd_username");
    localStorage.removeItem("spsd_is_admin");
  };

  if (!token) {
    return (
      <main className="pnb-shell pnb-shell--auth">
        <AuthPage onAuthenticated={handleAuthenticated} />
      </main>
    );
  }

  return (
    <main className="pnb-shell">
      <header className="pnb-header">
        <div className="pnb-branding">
          <img src="/images/pnb-logo.png" alt="PNB logo" className="pnb-logo" />
          <div>
            <p className="pnb-bank-name">Punjab National Bank</p>
            <h1>{appName}</h1>
            <p className="pnb-user-greeting">SPSD Integrated AI ASSISTANT</p>
          </div>
        </div>

        <div className="pnb-header-copy">
          <p className="pnb-user-greeting">Welcome, {username}</p>
          <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
            {showAdmin ? (
              <>
                <button
                  className={`auth-signout-button ${viewMode === "bot" ? "active" : ""}`}
                  type="button"
                  onClick={() => setViewMode("bot")}
                >
                  Bot
                </button>
                <button
                  className={`auth-signout-button ${viewMode === "admin" ? "active" : ""}`}
                  type="button"
                  onClick={() => setViewMode("admin")}
                >
                  Admin
                </button>
              </>
            ) : null}
            <button className="auth-signout-button" type="button" onClick={handleSignOut}>
              Sign out
            </button>
          </div>
        </div>
      </header>

      {viewMode === "bot" && (
        <section className="pnb-hero">
          <div className="pnb-copy">
            <div className="pnb-feature-grid">
              <div className="pnb-feature">Branch day-to-day query support</div>
              <div className="pnb-feature">Simple policy and process guidance</div>
              <div className="pnb-feature">Clear answers for routine banking tasks</div>
            </div>
          </div>
        </section>
      )}

      {viewMode === "bot" && <ChatWidget />}
      {viewMode === "admin" && showAdmin && (
        <>
          {agentObservabilityEnabled && <AgentObservability />}
          <DashboardInsights />
          <AdminUsers />
        </>
      )}
    </main>
  );
}
