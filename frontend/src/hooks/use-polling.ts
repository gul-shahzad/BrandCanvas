/**
 * Copyright 2025 Google LLC
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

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
