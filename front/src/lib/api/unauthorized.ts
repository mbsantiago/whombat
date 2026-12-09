import type { AxiosInstance } from "axios";

const PUBLIC_PAGES = ["/login", "/first"];
const PUBLIC_ENDPOINTS = ["/api/v1/auth/", "/api/v1/users/first/"];

/**
 * Send the user to the login page when the server answers 401.
 *
 * Every API route except login, registration and first-user setup requires a
 * session, so a 401 means the session is missing or has expired.
 */
export function redirectToLoginOnUnauthorized(
  instance: AxiosInstance,
  navigate: (url: string) => void = (url) => window.location.assign(url),
) {
  instance.interceptors.response.use(undefined, (error) => {
    const url: string = error?.config?.url ?? "";
    const isPublicEndpoint = PUBLIC_ENDPOINTS.some((prefix) =>
      url.includes(prefix),
    );

    if (
      error?.response?.status === 401 &&
      !isPublicEndpoint &&
      typeof window !== "undefined" &&
      !PUBLIC_PAGES.some((page) => window.location.pathname.startsWith(page))
    ) {
      const { pathname, search } = window.location;
      navigate(`/login?back=${encodeURIComponent(pathname + search)}`);
    }

    return Promise.reject(error);
  });
}
