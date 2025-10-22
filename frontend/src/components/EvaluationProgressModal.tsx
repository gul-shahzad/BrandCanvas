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

import { useEffect, useState, useCallback, useRef } from 'react';
import { 
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from '@/components/ui/dialog';
import { Progress } from '@/components/ui/progress';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { 
  CheckCircle, 
  XCircle, 
  Loader2, 
  AlertCircle,
  BarChart3,
  FileText
} from 'lucide-react';
import { Report, ReportStatus, CampaignEvaluationResult } from '@/lib/types';
import { campaignsAPI } from '@/lib/api/campaigns';

interface EvaluationProgressModalProps {
  isOpen: boolean;
  onClose: () => void;
  reportId: string | null;
  onEvaluationComplete?: (result: CampaignEvaluationResult) => void;
  onEvaluationFailed?: () => void;
  campaignName?: string;
}

export function EvaluationProgressModal({
  isOpen,
  onClose,
  reportId,
  onEvaluationComplete,
  onEvaluationFailed,
  campaignName = 'Campaign'
}: EvaluationProgressModalProps) {
  const [report, setReport] = useState<Report | null>(null);
  const [isPolling, setIsPolling] = useState(false);
  const isCompletedRef = useRef(false);
  const pollIntervalRef = useRef<NodeJS.Timeout | null>(null);

  // Memoize callbacks to prevent re-renders
  const handleComplete = useCallback((result: CampaignEvaluationResult) => {
    onEvaluationComplete?.(result);
  }, [onEvaluationComplete]);

  const handleFailed = useCallback(() => {
    onEvaluationFailed?.();
  }, [onEvaluationFailed]);

  const handleClose = useCallback(() => {
    // Reset state when closing
    setReport(null);
    onClose();
  }, [onClose]);

  useEffect(() => {
    let pollTimeout: NodeJS.Timeout | null = null;
    let pollAttempts = 0;
    const maxPollAttempts = 100; // Max 5 minutes of polling (100 * 3 seconds)

    // Reset flags when modal opens with new report
    if (isOpen && reportId) {
      isCompletedRef.current = false;
    }

    if (!isOpen || !reportId) {
      setIsPolling(false);
      // Clear any existing interval
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
        pollIntervalRef.current = null;
      }
      return;
    }

    setIsPolling(true);
    
    const pollReport = async () => {
      // Check if already completed to prevent duplicate requests
      if (isCompletedRef.current) {
        return;
      }

      // Stop polling if we've reached max attempts
      if (pollAttempts >= maxPollAttempts) {
        isCompletedRef.current = true;
        setIsPolling(false);
        if (pollIntervalRef.current) {
          clearInterval(pollIntervalRef.current);
          pollIntervalRef.current = null;
        }
        // Close modal after timeout
        setTimeout(() => {
          handleClose();
        }, 2000);
        return;
      }

      pollAttempts++;

      try {
        const updatedReport = await campaignsAPI.getReport(reportId);
        
        // Only update state if not completed
        if (!isCompletedRef.current) {
          setReport(updatedReport);

          // Stop polling if evaluation is complete or failed
          if (updatedReport.status === ReportStatus.COMPLETED || 
              updatedReport.status === ReportStatus.FAILED) {
            
            // Set flag immediately to prevent any further polling
            isCompletedRef.current = true;
            setIsPolling(false);
            
            // Clear interval immediately
            if (pollIntervalRef.current) {
              clearInterval(pollIntervalRef.current);
              pollIntervalRef.current = null;
            }

            if (updatedReport.status === ReportStatus.COMPLETED && updatedReport.result) {
              // Call completion handler first (this resets the status)
              handleComplete(updatedReport.result);
              
              // Auto-close modal after a short delay to show the success state
              setTimeout(() => {
                handleClose();
              }, 1500);
            } else if (updatedReport.status === ReportStatus.FAILED) {
              // Call failed handler first (this resets the status)
              handleFailed();
              
              // Auto-close modal after showing error
              setTimeout(() => {
                handleClose();
              }, 2000);
            }
          }
        }
      } catch (error) {
        console.error('Failed to poll report status:', error);
        // Continue polling even if one request fails, but count it as an attempt
      }
    };

    // Initial poll after a small delay to ensure backend has started processing
    pollTimeout = setTimeout(pollReport, 500);
    
    // Set up interval for subsequent polls
    pollIntervalRef.current = setInterval(() => {
      if (!isCompletedRef.current) {
        pollReport();
      }
    }, 3000);

    // Cleanup on unmount
    return () => {
      isCompletedRef.current = true; // Ensure no more polling happens
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
        pollIntervalRef.current = null;
      }
      if (pollTimeout) {
        clearTimeout(pollTimeout);
      }
      setIsPolling(false);
    };
  }, [isOpen, reportId, handleComplete, handleFailed, handleClose]); // Removed toast to prevent re-renders

  const getStatusIcon = () => {
    if (!report) return <Loader2 className="h-5 w-5 animate-spin" />;
    
    switch (report.status) {
      case ReportStatus.PENDING:
        return <AlertCircle className="h-5 w-5 text-yellow-500" />;
      case ReportStatus.IN_PROGRESS:
        return <Loader2 className="h-5 w-5 animate-spin text-blue-500" />;
      case ReportStatus.COMPLETED:
        return <CheckCircle className="h-5 w-5 text-green-500" />;
      case ReportStatus.FAILED:
        return <XCircle className="h-5 w-5 text-red-500" />;
      default:
        return <AlertCircle className="h-5 w-5" />;
    }
  };

  const getStatusColor = () => {
    if (!report) return 'secondary';
    
    switch (report.status) {
      case ReportStatus.PENDING:
        return 'outline';
      case ReportStatus.IN_PROGRESS:
        return 'default';
      case ReportStatus.COMPLETED:
        return 'default';
      case ReportStatus.FAILED:
        return 'destructive';
      default:
        return 'secondary';
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-[500px]">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <BarChart3 className="h-5 w-5" />
            Evaluating {campaignName}
          </DialogTitle>
          <DialogDescription>
            {report?.current_step || 'Initializing evaluation...'}
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4 py-4">
          {/* Status Badge */}
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium">Status</span>
            <Badge variant={getStatusColor() as any} className="flex items-center gap-1">
              {getStatusIcon()}
              <span>{report?.status.replace('_', ' ') || 'LOADING'}</span>
            </Badge>
          </div>

          {/* Progress Bar */}
          {report && (report.status === ReportStatus.IN_PROGRESS || report.status === ReportStatus.COMPLETED) && (
            <div className="space-y-2">
              <div className="flex items-center justify-between text-sm">
                <span className="font-medium">Progress</span>
                <span className="text-muted-foreground">
                  {report.progress}%
                </span>
              </div>
              <Progress value={report.progress} className="h-2" />
            </div>
          )}

          {/* Asset Progress */}
          {report && report.total_assets > 0 && (
            <Card>
              <CardContent className="pt-6">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <FileText className="h-4 w-4 text-muted-foreground" />
                    <span className="text-sm font-medium">Assets Evaluated</span>
                  </div>
                  <span className="text-sm font-bold">
                    {report.completed_assets} / {report.total_assets}
                  </span>
                </div>
              </CardContent>
            </Card>
          )}

          {/* Results Summary (when complete) */}
          {report?.status === ReportStatus.COMPLETED && report.result && (
            <Card className="border-green-200 bg-green-50/50">
              <CardContent className="pt-6">
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium">Average Score</span>
                    <span className="text-2xl font-bold text-green-600">
                      {(report.result.mean_score * 100).toFixed(1)}%
                    </span>
                  </div>
                  <p className="text-sm text-muted-foreground">
                    Successfully evaluated all {report.total_assets} assets against the brand guidelines.
                  </p>
                </div>
              </CardContent>
            </Card>
          )}

          {/* Error Message (if failed) */}
          {report?.status === ReportStatus.FAILED && report.error_message && (
            <Card className="border-red-200 bg-red-50/50">
              <CardContent className="pt-6">
                <div className="flex items-start gap-2">
                  <XCircle className="h-4 w-4 text-red-500 mt-0.5" />
                  <div className="flex-1">
                    <p className="text-sm font-medium text-red-900">Evaluation Failed</p>
                    <p className="text-sm text-red-700 mt-1">{report.error_message}</p>
                  </div>
                </div>
              </CardContent>
            </Card>
          )}
        </div>

        {/* Actions */}
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>
            Close
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}