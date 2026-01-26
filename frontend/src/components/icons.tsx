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

import type { SVGProps } from 'react';

export function BrandCanvasIcon(props: SVGProps<SVGSVGElement>) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      {...props}
    >
      <path d="M14 12c0 2.2-1.8 4-4 4H4V8h6c2.2 0 4 1.8 4 4Z" />
      <path d="M4 8v8" />
      <path d="M14 8v1.5" />
      <path d="M20 12v1.5" />
      <path d="M14 18v-1.5" />
      <path d="M20 6v1.5" />
      <path d="M17 15v1.5" />
      <path d="M17 9V7.5" />
    </svg>
  );
}
