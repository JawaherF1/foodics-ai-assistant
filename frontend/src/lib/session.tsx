import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from "react";

import { ApiError } from "../api/client";
import { authApi } from "../api/endpoints";
import type { SessionUser } from "../api/types";

interface SessionState {
  user: SessionUser | null;
  isLoading: boolean;
  setUser: (user: SessionUser | null) => void;
  logout: () => Promise<void>;
}

const SessionContext = createContext<SessionState | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<SessionUser | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    authApi
      .me()
      .then(setUser)
      .catch((error: unknown) => {
        if (!(error instanceof ApiError && error.status === 401)) {
          console.error(error);
        }
      })
      .finally(() => setIsLoading(false));
  }, []);

  useEffect(() => {
    // All tabs share one session cookie. When this tab comes back into view, re-check who is logged
    // in: if another tab switched accounts or logged out, reload instead of acting as the old user.
    async function checkSessionOnReturn() {
      if (document.visibilityState !== "visible" || isLoading) return;
      const current = await authApi.me().catch(() => null);
      if ((current?.id ?? null) !== (user?.id ?? null)) {
        window.location.reload();
      }
    }
    document.addEventListener("visibilitychange", checkSessionOnReturn);
    window.addEventListener("focus", checkSessionOnReturn);
    return () => {
      document.removeEventListener("visibilitychange", checkSessionOnReturn);
      window.removeEventListener("focus", checkSessionOnReturn);
    };
  }, [user, isLoading]);

  const logout = useCallback(async () => {
    await authApi.logout();
    setUser(null);
  }, []);

  return <SessionContext.Provider value={{ user, isLoading, setUser, logout }}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionState {
  const session = useContext(SessionContext);
  if (!session) {
    throw new Error("useSession must be used inside SessionProvider");
  }
  return session;
}
