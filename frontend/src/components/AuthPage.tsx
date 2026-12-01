import { FormEvent, useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { loginUser, changePassword } from "../api/auth";

interface AuthPageProps {
  onAuthenticated: (token: string, username: string) => void;
}

const passwordHint =
  "Password must be at least 8 characters long and include both letters and numbers.";

function validatePassword(password: string) {
  if (password.length < 8) {
    return "Password must be at least 8 characters long.";
  }
  if (!/[A-Za-z]/.test(password) || !/[0-9]/.test(password)) {
    return "Password must contain both letters and numbers.";
  }
  return null;
}

function normalizeAuthError(error: unknown) {
  const message =
    error instanceof Error ? error.message : String(error ?? "Unexpected error");

  return message;
}

export function AuthPage({ onAuthenticated }: AuthPageProps) {
  const [mode, setMode] = useState<"login" | "force_change">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [newPassword, setNewPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showNewPassword, setShowNewPassword] = useState(false);

  const buttonLabel = "Sign in";

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setMessage(null);
    setError(null);

    setIsSubmitting(true);

    try {
      const response = await loginUser({ username, password });
      localStorage.setItem("spsd_token", response.access_token);
      localStorage.setItem("spsd_is_admin", response.is_admin ? "1" : "0");
      localStorage.setItem("spsd_username", username);
      if (response.must_change_password) {
        setMode("force_change");
      } else {
        onAuthenticated(response.access_token, username);
      }
    } catch (err) {
      const message = normalizeAuthError(err);
      setError(message);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleForceChangeSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setMessage(null);
    setError(null);
    const passErr = validatePassword(newPassword);
    if (passErr) {
      setError(passErr);
      return;
    }
    setIsSubmitting(true);
    try {
      await changePassword({ new_password: newPassword });
      const token = localStorage.getItem("spsd_token") || "";
      onAuthenticated(token, localStorage.getItem("spsd_username") || "");
    } catch (err) {
      setError(String(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  const signupFields = null;

  return (
    <div className="auth-card">
      <div className="auth-header">
        <div>
          <p className="pnb-bank-name">Punjab National Bank</p>
          <h1 className="auth-title">SIAA</h1>
          <p className="auth-description">Sign in to access the SPSD bot.</p>
        </div>
      </div>

      <div className="auth-toggle">
        <button type="button" className="active" onClick={() => setMode("login")}>Login</button>
      </div>

      {mode === "login" && (
        <form className="auth-form" onSubmit={handleSubmit}>
          {signupFields}

          {/* small forgot button moved into primary action stack */}

          <label>
            User ID
            <input
              type="text"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              placeholder="User ID"
              required
            />
          </label>

          <label>
            Password
            <span className="password-input-wrap">
              <input
                type={showPassword ? "text" : "password"}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                placeholder="Password"
                required
              />
              <button
                type="button"
                className="password-visibility-button"
                onClick={() => setShowPassword((visible) => !visible)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                title={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? <EyeOff size={20} /> : <Eye size={20} />}
              </button>
            </span>
          </label>

          <div className="auth-actions">
            <div className="primary-wrap">
              <button className="auth-auth-button" type="submit" disabled={isSubmitting}>
                {buttonLabel}
              </button>
            </div>
            {message && <p className="auth-message auth-success">{message}</p>}
            {error && <p className="auth-message auth-error">{error}</p>}
          </div>
        </form>
      )}

      {mode === "force_change" && (
        <form className="auth-form" onSubmit={handleForceChangeSubmit}>
          <label>
            New Password
            <span className="password-input-wrap">
              <input
                type={showNewPassword ? "text" : "password"}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="New password"
              />
              <button
                type="button"
                className="password-visibility-button"
                onClick={() => setShowNewPassword((visible) => !visible)}
                aria-label={showNewPassword ? "Hide password" : "Show password"}
                title={showNewPassword ? "Hide password" : "Show password"}
              >
                {showNewPassword ? <EyeOff size={20} /> : <Eye size={20} />}
              </button>
            </span>
            <small className="auth-hint">{passwordHint}</small>
          </label>

          <div className="auth-actions">
            <button className="auth-auth-button" type="submit" disabled={isSubmitting}>
              Change password
            </button>
            <button type="button" onClick={() => setMode("login")} className="auth-link-button">
              Back to login
            </button>
            {message && <p className="auth-message auth-success">{message}</p>}
            {error && <p className="auth-message auth-error">{error}</p>}
          </div>
        </form>
      )}
    </div>
  );
}
