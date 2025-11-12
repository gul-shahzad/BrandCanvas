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

import { AuthenticatedAPIClient } from "./client";

export interface SignedURLResponse {
  signed_url: string;
  gcs_url: string;
}

export class UploadsAPIClient extends AuthenticatedAPIClient {
  constructor(baseUrl?: string) {
    super(baseUrl);
  }

  async getSignedUrl(
    file: File,
    fileName: string
  ): Promise<SignedURLResponse> {
    const response = await this.authenticatedFetch(
      `${this.baseUrl}/api/v1/uploads/signed-url`,
      {
        method: "POST",
        body: JSON.stringify({
          file_name: fileName,
          content_type: file.type,
        }),
      }
    );

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || "Failed to get signed URL");
    }

    return response.json();
  }

  uploadFileToGCS(
    signedUrl: string,
    file: File,
    onUploadProgress: (progress: number) => void
  ): Promise<void> {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("PUT", signedUrl, true);
      xhr.setRequestHeader("Content-Type", file.type);

      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) {
          const progress = Math.round((event.loaded / event.total) * 100);
          onUploadProgress(progress);
        }
      };

      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          onUploadProgress(100);
          resolve();
        } else {
          reject(new Error(`Upload failed with status: ${xhr.status}`));
        }
      };

      xhr.onerror = () => {
        reject(new Error("Upload failed due to a network error."));
      };

      xhr.send(file);
    });
  }
}

export const uploadsAPI = new UploadsAPIClient();

