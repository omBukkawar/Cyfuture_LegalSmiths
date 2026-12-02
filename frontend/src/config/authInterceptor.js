import axios from "axios";
import { NODE_API_URL } from "./api";
import { clearSession, isTokenValid } from "../utils/auth";

// Access tokens last 15 minutes. This keeps users signed in by swapping an expired one
// for a new one (using the 7-day refresh token) before or after a Node API call fails.

const AUTH_PATHS = ["/login", "/register", "/refresh-token", "/logout"];
let refreshInFlight = null;

const needsSession = (url = "") =>
  url.startsWith(NODE_API_URL) && !AUTH_PATHS.some((path) => url.endsWith(path));

// Concurrent callers share one request, because each refresh token works only once
const refreshAccessToken = () => {
  refreshInFlight ??= axios
    .post(`${NODE_API_URL}/refresh-token`, { refreshToken: localStorage.getItem("refreshToken") })
    .then(({ data }) => {
      localStorage.setItem("accessToken", data.accessToken);
      localStorage.setItem("refreshToken", data.refreshToken);
      return data.accessToken;
    })
    .catch((err) => {
      // Only sign out when the server rejected the token, not on a network problem
      if ([401, 403, 404].includes(err.response?.status)) {
        clearSession();
        window.location.assign("/login");
      }
      throw err;
    })
    .finally(() => {
      refreshInFlight = null;
    });
  return refreshInFlight;
};

axios.interceptors.request.use(async (config) => {
  if (
    needsSession(config.url) &&
    config.headers.Authorization &&
    !isTokenValid(localStorage.getItem("accessToken")) &&
    isTokenValid(localStorage.getItem("refreshToken"))
  ) {
    config.headers.Authorization = `Bearer ${await refreshAccessToken()}`;
  }
  return config;
});

axios.interceptors.response.use(undefined, async (error) => {
  const { config, response } = error;
  if (response?.data?.expired && needsSession(config?.url) && !config.retriedAfterRefresh) {
    const token = await refreshAccessToken();
    return axios({
      ...config,
      retriedAfterRefresh: true,
      headers: { ...config.headers, Authorization: `Bearer ${token}` },
    });
  }
  throw error;
});
