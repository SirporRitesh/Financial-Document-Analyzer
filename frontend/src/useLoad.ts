import { useCallback, useEffect, useState } from "react";

/** Loads on mount and whenever `load` changes; `retry` runs it again. */
export function useLoad<T>(load: () => Promise<T>) {
  const [state, setState] = useState<{ data?: T; error?: unknown }>({});
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let current = true;
    setState({});
    load().then(
      (data) => current && setState({ data }),
      (error) => current && setState({ error }),
    );
    return () => {
      current = false;
    };
  }, [load, attempt]);

  return { ...state, retry: useCallback(() => setAttempt((n) => n + 1), []) };
}
