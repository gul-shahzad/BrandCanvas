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

"use client";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Progress } from "@/components/ui/progress";
import { guidelinesAPI } from "@/lib/api/guidelines";
import { Guideline, GuidelineStatus } from "@/lib/types";
import {
  AlertCircle,
  CheckCircle,
  FileText,
  Loader2,
  XCircle,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

interface GuidelineProcessingModalProps {
  isOpen: boolean;
  onClose: () => void;
  guidelineId: string | null;
  guidelineName: string;
  onProcessingComplete: () => void;
  onProcessingFailed: () => void;
}

export function GuidelineProcessingModal({
  isOpen,
  onClose,
  guidelineId,
  guidelineName,
  onProcessingComplete,
  onProcessingFailed,
}: GuidelineProcessingModalProps) {
  const [guideline, setGuideline] = useState<Guideline | null>(null);
  const [isPolling, setIsPolling] = useState(false);
  const isCompletedRef = useRef(false);
  const pollIntervalRef = useRef<NodeJS.Timeout | null>(null);

  const handleComplete = useCallback(() => {
    onProcessingComplete?.();
  }, [onProcessingComplete]);

  const handleFailed = useCallback(() => {
    onProcessingFailed?.();
  }, [onProcessingFailed]);

  const handleClose = useCallback(() => {
    setGuideline(null);
    onClose();
  }, [onClose]);

  useEffect(() => {
    let pollTimeout: NodeJS.Timeout | null = null;
    let pollAttempts = 0;
    const maxPollAttempts = 100;

    if (isOpen && guidelineId) {
      isCompletedRef.current = false;
    }

    if (!isOpen || !guidelineId) {
      setIsPolling(false);
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
        pollIntervalRef.current = null;
      }
      return;
    }

    setIsPolling(true);

    const pollGuideline = async () => {
      if (isCompletedRef.current) {
        return;
      }

      if (pollAttempts >= maxPollAttempts) {
        isCompletedRef.current = true;
        setIsPolling(false);
        if (pollIntervalRef.current) {
          clearInterval(pollIntervalRef.current);
          pollIntervalRef.current = null;
        }
        setTimeout(() => {
          handleClose();
        }, 5000);
        return;
      }

      pollAttempts++;

      try {
        const updatedGuideline = await guidelinesAPI.getGuideline(guidelineId);

        if (!isCompletedRef.current) {
          if (
            updatedGuideline.status === GuidelineStatus.IN_PROGRESS &&
            (updatedGuideline.progress ?? 0) < 99
          ) {
            const currentProgress =
              guideline?.progress ?? updatedGuideline.progress ?? 0;
            updatedGuideline.progress = Math.min(currentProgress + 10, 99);
          }
          setGuideline(updatedGuideline);

          if (
            updatedGuideline.status === GuidelineStatus.COMPLETED ||
            updatedGuideline.status === GuidelineStatus.FAILED
          ) {
            isCompletedRef.current = true;
            setIsPolling(false);

            if (pollIntervalRef.current) {
              clearInterval(pollIntervalRef.current);
              pollIntervalRef.current = null;
            }

            if (updatedGuideline.status === GuidelineStatus.COMPLETED) {
              handleComplete();
              setTimeout(() => {
                handleClose();
              }, 1500);
            } else if (updatedGuideline.status === GuidelineStatus.FAILED) {
              handleFailed();
              setTimeout(() => {
                handleClose();
              }, 2000);
            }
          }
        }
      } catch (error) {
        console.error('Failed to poll guideline status:', error);
      }
    };

    pollTimeout = setTimeout(pollGuideline, 5000);

    pollIntervalRef.current = setInterval(() => {
      if (!isCompletedRef.current) {
        pollGuideline();
      }
    }, 5000);

    return () => {
      isCompletedRef.current = true;
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
        pollIntervalRef.current = null;
      }
      if (pollTimeout) {
        clearTimeout(pollTimeout);
      }
      setIsPolling(false);
    };
  }, [isOpen, guidelineId, handleComplete, handleFailed, handleClose, guideline?.progress]);

  const getStatusIcon = () => {
    if (!guideline) return <Loader2 className="h-5 w-5 animate-spin" />;

    switch (guideline.status) {
      case GuidelineStatus.PENDING:
        return <AlertCircle className="h-5 w-5 text-yellow-500" />;
      case GuidelineStatus.IN_PROGRESS:
        return <Loader2 className="h-5 w-5 animate-spin text-white" />;
      case GuidelineStatus.COMPLETED:
        return <CheckCircle className="h-5 w-5 text-green-500" />;
      case GuidelineStatus.FAILED:
        return <XCircle className="h-5 w-5 text-red-500" />;

      default:
        return <AlertCircle className="h-5 w-5" />;
    }
  };

  const getStatusColor = () => {
    if (!guideline) return "secondary";

    switch (guideline.status) {
      case GuidelineStatus.PENDING:
        return "outline";

      case GuidelineStatus.IN_PROGRESS:
        return "default";

      case GuidelineStatus.COMPLETED:
        return "default";

      case GuidelineStatus.FAILED:
        return "destructive";

      default:
        return "secondary";
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-[500px]">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <FileText className="h-5 w-5" />
            Processing {guidelineName}
          </DialogTitle>

          <DialogDescription>
            {guideline?.current_step || "Initializing..."}
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4 py-4">
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium">Status</span>

            <Badge
              variant={getStatusColor() as any}
              className="flex items-center gap-1"
            >
              {getStatusIcon()}

              <span>{guideline?.status?.replace("_", " ") || "LOADING"}</span>
            </Badge>
          </div>

          {guideline &&
            (guideline.status === GuidelineStatus.IN_PROGRESS ||
              guideline.status === GuidelineStatus.COMPLETED) && (
              <div className="space-y-2">
                <div className="flex items-center justify-between text-sm">
                  <span className="font-medium">Progress</span>

                  <span className="text-muted-foreground">
                    {guideline.progress}%
                  </span>
                </div>

                <Progress value={guideline.progress} className="h-2" />
              </div>
            )}

          {guideline?.status === GuidelineStatus.COMPLETED && (
            <Card className="border-green-200 bg-green-50/50">
              <CardContent className="pt-6">
                <div className="flex items-center gap-2">
                  <CheckCircle className="h-5 w-5 text-green-500" />

                  <div>
                    <p className="text-sm font-medium text-green-900">
                      Processing Complete
                    </p>

                    <p className="text-sm text-muted-foreground mt-1">
                      The guideline is now ready to be used.
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>
          )}

          {guideline?.status === GuidelineStatus.FAILED &&
            guideline.error_message && (
              <Card className="border-red-200 bg-red-50/50">
                <CardContent className="pt-6">
                  <div className="flex items-start gap-2">
                    <XCircle className="h-4 w-4 text-red-500 mt-0.5" />

                    <div className="flex-1">
                      <p className="text-sm font-medium text-red-900">
                        Processing Failed
                      </p>

                      <p className="text-sm text-red-700 mt-1">
                        {guideline.error_message}
                      </p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            )}
        </div>

        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>
            Close
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
