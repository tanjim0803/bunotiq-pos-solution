"use client";

/**
 * The signed-in staff member.
 *
 * The session is an opaque server-side token in an `HttpOnly` cookie.
 * This provider asks the server who the caller is, once, and holds the
 * answer for the tree below it.
 *
 * **The provider is a convenience, not a control.** Everything it holds
 * — the permissions, the roles, the staff member's name — comes from
 * the server, and the server re-checks every request regardless of what
 * this says. Hiding a button is a courtesy to the operator; it is not
 * access control, and the code that enforces the rule is on the server.
 */

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { currentSession, logout as logoutRequest, type SessionInfo } from "@/lib/api/auth";

type SessionContextValue = {
  /** Who is signed in, or `null` while the answer is still coming. */
  session: SessionInfo | null;

  /** Whether the answer has come back. */
  loading: boolean;

  /** Whether the caller holds a permission. */
  can: (permission: string) => boolean;

  /** Sign out, and return to the sign-in screen. */
  signOut: () => Promise<void>;
};

const SessionContext = createContext<SessionContextValue | null>(null);

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [session, setSession] = useState<SessionInfo | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;

    void (async () => {
      const result = await currentSession();
      if (cancelled) return;

      setSession(result);
      setLoading(false);

      // Nobody is signed in, and this is a dashboard route. The sign-in
      // screen is where they belong.
      if (!result) {
        router.replace("/login");
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [router]);

  const can = useCallback(
    (permission: string) => {
      if (!session) return false;
      // The owner holds every permission. The server applies the same
      // bypass, so the two agree.
      if (session.is_owner) return true;
      return session.permissions.includes(permission);
    },
    [session],
  );

  const signOut = useCallback(async () => {
    try {
      await logoutRequest();
    } catch {
      // The session is being abandoned either way. A sign-out that
      // failed to reach the server still leaves the operator out of the
      // workspace, and the server's session timeout will end it.
    }
    setSession(null);
    router.replace("/login");
  }, [router]);

  const value = useMemo<SessionContextValue>(
    () => ({ session, loading, can, signOut }),
    [session, loading, can, signOut],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

/** The signed-in staff member, and the rights that go with them. */
export function useSession(): SessionContextValue {
  const value = useContext(SessionContext);
  if (!value) {
    throw new Error("useSession must be used inside a SessionProvider.");
  }
  return value;
}

/**
 * Whether the caller holds a permission.
 *
 * This is a **UI aid**. It decides whether to draw a button, not
 * whether the action is allowed. The server decides that, and the
 * server's decision is the one that counts.
 */
export function usePermission(permission: string): boolean {
  return useSession().can(permission);
}
