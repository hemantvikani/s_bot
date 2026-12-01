export interface RegisterRequest {
  email: string;
  full_name: string;
  date_of_birth: string;
  username: string;
  password: string;
  is_admin?: boolean;
}

export interface LoginRequest {
  username: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  session_id?: number;
  must_change_password?: boolean;
  is_admin?: boolean;
}

export interface UserResponse {
  username: string;
  email: string;
  full_name: string;
  date_of_birth: string;
  is_admin?: boolean;
}

export interface FeedbackRequest {
  is_positive: boolean;
  comment?: string | null;
}

export interface BotHitCount {
  username: string;
  hits: number;
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const token = localStorage.getItem("spsd_token");
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options?.headers ?? {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    ...options,
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || `Request failed with status ${response.status}`);
  }

  return response.json() as Promise<T>;
}

export function registerUser(data: RegisterRequest): Promise<UserResponse> {
  return request<UserResponse>("/api/auth/register", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function loginUser(data: LoginRequest): Promise<TokenResponse> {
  return request<TokenResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function logoutUser(): Promise<{ success: boolean }> {
  return request<{ success: boolean }>("/api/auth/logout", {
    method: "POST",
  });
}

export function getCurrentUser(): Promise<UserResponse> {
  return request<UserResponse>("/api/auth/me");
}

export function changePassword(data: { new_password: string }): Promise<{ success: boolean; message?: string }> {
  return request<{ success: boolean; message?: string }>("/api/auth/change-password", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function adminCreateUser(data: RegisterRequest): Promise<UserResponse> {
  return request<UserResponse>("/api/admin/users", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function adminSetUserPassword(username: string, data: { new_password: string; must_change_password?: boolean; is_admin?: boolean }): Promise<{ success: boolean; message?: string }> {
  return request<{ success: boolean; message?: string }>(`/api/admin/users/${username}/password`, {
    method: "POST",
    body: JSON.stringify(data),
  });
}

export function submitChatFeedback(data: FeedbackRequest): Promise<{ success: boolean }> {
  return request<{ success: boolean }>("/api/chat/feedback", {
    method: "POST",
    body: JSON.stringify(data),
  });
}
