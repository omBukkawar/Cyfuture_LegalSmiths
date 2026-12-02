import { NODE_API_URL } from "../config/api";

/**
 * Centralized Authentication & Token Management Utilities
 */

// Decode JWT payload without verifying signature (client-side expiry check only)
function decodeTokenPayload(token) {
  try {
    return JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
  } catch {
    return null;
  }
}

export const isTokenValid = (token) => {
  const exp = token ? decodeTokenPayload(token)?.exp : null;
  return Boolean(exp) && exp * 1000 > Date.now();
};

// An expired access token is fine while the refresh token is valid (see authInterceptor.js)
export const isAuthenticated = () =>
  isTokenValid(localStorage.getItem("accessToken")) ||
  isTokenValid(localStorage.getItem("refreshToken"));

export const clearSession = () => {
  localStorage.removeItem("accessToken");
  localStorage.removeItem("refreshToken");
  localStorage.removeItem("user");
};

export const getUser = () => {
  try {
    const userStr = localStorage.getItem("user");
    return userStr ? JSON.parse(userStr) : null;
  } catch (err) {
    console.error("Failed to parse user from localStorage:", err);
    return null;
  }
};

export const logout = (navigate) => {
  // Revoke the refresh token on the server; signing out locally never waits for it
  const token = localStorage.getItem("accessToken");
  if (isTokenValid(token)) {
    fetch(`${NODE_API_URL}/logout`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      keepalive: true,
    }).catch(() => {});
  }
  clearSession();

  if (navigate) {
    navigate("/login", { replace: true });
  } else {
    window.location.href = "/login";
  }
};
