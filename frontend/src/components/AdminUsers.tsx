import { useState } from "react";
import { RegisterRequest, adminCreateUser, adminSetUserPassword } from "../api/auth";

export function AdminUsers() {
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  // Create user form
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [dob, setDob] = useState("");
  const [password, setPassword] = useState("");
  const [makeAdminOnCreate, setMakeAdminOnCreate] = useState(false);

  // Admin set password
  const [targetUser, setTargetUser] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [forceChange, setForceChange] = useState(true);

  const parseApiError = (error: any): string => {
    const raw = String(error?.message ?? error ?? "");

    if (!raw) return "Request failed. Please try again.";

    if (raw.includes("Input should be a valid dictionary or object") || raw.includes("model_attributes_type")) {
      return "The request payload was malformed. Please check the form values and submit again.";
    }

    if (raw.includes("401") || raw.includes("Unauthorized")) {
      return "Admin access was rejected. Please verify the admin key and try again.";
    }

    if (raw.includes("400") || raw.includes("Bad Request")) {
      return "The request was invalid. Check the username, email, password, and date fields.";
    }

    return raw;
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    setErr(null);
    try {
      const data: RegisterRequest = {
        username,
        email,
        full_name: fullName,
        date_of_birth: dob,
        password,
        is_admin: makeAdminOnCreate,
      };
      const resp = await adminCreateUser(data);
      setMsg(`Created ${resp.username}`);
    } catch (e: any) {
      setErr(parseApiError(e));
    }
  };

  const handleSetPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    setErr(null);
    try {
      await adminSetUserPassword(targetUser, { new_password: newPassword, must_change_password: forceChange });
      setMsg(`Password updated for ${targetUser}`);
    } catch (e: any) {
      setErr(parseApiError(e));
    }
  };

  return (
    <div className="admin-panel">
      <div className="admin-panel-header">
        <div>
          <div className="admin-panel-badge">Administration</div>
          <h2>User Management</h2>
        </div>
      </div>

      <div className="admin-grid">
        <section className="admin-section-card">
          <div className="admin-section-head">
            <h3>Create User</h3>
            <span className="admin-pill">New account</span>
          </div>
          <form className="admin-form" onSubmit={handleCreate}>
            <div className="form-grid two-column">
              <label>
                <span>Username</span>
                <input value={username} onChange={(e) => setUsername(e.target.value)} required />
              </label>
              <label>
                <span>Email</span>
                <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
              </label>
            </div>

            <div className="form-grid">
              <label>
                <span>Full name</span>
                <input value={fullName} onChange={(e) => setFullName(e.target.value)} required />
              </label>
              <label>
                <span>Date of birth</span>
                <input type="date" value={dob} onChange={(e) => setDob(e.target.value)} required />
              </label>
              <label>
                <span>Temporary password</span>
                <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
              </label>
            </div>

            <div className="admin-toggle-list">
              <label className="toggle-row">
                <input
                  type="checkbox"
                  checked={makeAdminOnCreate}
                  onChange={(e) => setMakeAdminOnCreate(e.target.checked)}
                />
                <span>Make admin on creation</span>
              </label>
            </div>

            <div className="admin-form-actions">
              <button className="admin-primary-btn" type="submit">Create user</button>
            </div>
          </form>
        </section>

        <section className="admin-section-card">
          <div className="admin-section-head">
            <h3>Update Password</h3>
            <span className="admin-pill neutral">Access</span>
          </div>
          <form className="admin-form" onSubmit={handleSetPassword}>
            <div className="form-grid">
              <label>
                <span>Username</span>
                <input value={targetUser} onChange={(e) => setTargetUser(e.target.value)} required />
              </label>
              <label>
                <span>New password</span>
                <input type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} required />
              </label>
            </div>

            <div className="admin-toggle-list">
              <label className="toggle-row">
                <input type="checkbox" checked={forceChange} onChange={(e) => setForceChange(e.target.checked)} />
                <span>Force change on next login</span>
              </label>
            </div>

            <div className="admin-form-actions">
              <button className="admin-primary-btn" type="submit">Set password</button>
            </div>
          </form>
        </section>
      </div>

      {msg && <p className="auth-message auth-success">{msg}</p>}
      {err && <p className="auth-message auth-error">{err}</p>}
    </div>
  );
}

export default AdminUsers;
