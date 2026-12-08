"use client";

/**
 * The navigation the signed-in member may actually use.
 *
 * The permission on each nav item is the **server's** permission — the
 * same key the route is guarded by — so the sidebar and the server
 * agree about who sees what. Hiding is a courtesy; the server's check
 * is the control.
 *
 * A group whose children are **all** hidden disappears with them. An
 * empty group is worse than no group: it invites the operator to open
 * it and find nothing inside.
 */

import { useMemo } from "react";
import { navItems, type NavItem } from "@/components/layout/nav-data";
import { useSession } from "@/components/auth/session-provider";

export function useVisibleNav(): NavItem[] {
  const { can, session } = useSession();

  return useMemo(() => {
    // While the session is still being fetched, nothing is shown. A
    // flash of the full navigation would tell the member what they
    // cannot reach.
    if (!session) return [];

    return navItems
      .map((item) => {
        if (!item.children) {
          return item.permission && !can(item.permission) ? null : item;
        }

        const children = item.children.filter(
          (child) => !child.permission || can(child.permission),
        );

        if (children.length === 0) return null;

        return { ...item, children };
      })
      .filter((item): item is NavItem => item !== null);
  }, [can, session]);
}
