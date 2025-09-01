'use client';

import {useRef, useCallback} from 'react';

type PollingCallback = (param: any) => Promise<void>;

/**
 * Custom hook for polling an async function.
 * @param callback The function to poll.
 * @param interval The polling interval in milliseconds.
 */
export function usePolling(callback: PollingCallback, interval: number = 5000) {
  const intervalId = useRef<NodeJS.Timeout | null>(null);

  const stopPolling = useCallback(() => {
    if (intervalId.current) {
      clearInterval(intervalId.current);
      intervalId.current = null;
    }
  }, []);

  const startPolling = useCallback(
    (param: any) => {
      stopPolling(); // Ensure no multiple polling loops are running
      callback(param); // Initial call
      intervalId.current = setInterval(() => {
        callback(param);
      }, interval);
    },
    [callback, interval, stopPolling]
  );

  return {startPolling, stopPolling};
}
