import { useCallback, useEffect, useState } from "react";

import { formatRoute, parseRoute, type Route, type RouteContext } from "@/lib/route";

export type Navigate = (route: Route, options?: { replace?: boolean }) => void;

export function useRoute(context: RouteContext): [Route, Navigate] {
  const [route, setRoute] = useState<Route>(() => parseRoute(window.location.hash, context));

  useEffect(() => {
    const sync = () => {
      setRoute(parseRoute(window.location.hash, context));
    };
    window.addEventListener("hashchange", sync);
    window.addEventListener("popstate", sync);
    return () => {
      window.removeEventListener("hashchange", sync);
      window.removeEventListener("popstate", sync);
    };
  }, [context]);

  const navigate = useCallback<Navigate>((next, options) => {
    const hash = formatRoute(next);
    if (options?.replace) {
      window.history.replaceState(null, "", hash === "#" ? window.location.pathname : hash);
    } else if (hash === "#") {
      window.history.pushState(null, "", window.location.pathname);
    } else {
      window.history.pushState(null, "", hash);
    }
    setRoute(next);
  }, []);

  return [route, navigate];
}
