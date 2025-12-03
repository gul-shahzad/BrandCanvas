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

import { useState, useEffect, useCallback } from 'react';
import { useParams } from 'next/navigation';
import { Campaign, CampaignStatus, AssetGroup, Guideline } from '@/lib/types';
import { campaignsAPI } from '@/lib/api/campaigns';
import { guidelinesAPI } from '@/lib/api/guidelines';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { AssetModal } from '@/components/AssetModal';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import Image from 'next/image';
import {
  ArrowLeft,
  Calendar,
  Folder,
  PlusCircle,
  ShieldCheck,
  FileText,
  Clock,
  CheckCircle,
  AlertCircle,
  XCircle,
  MinusCircle,
  Edit,
  Play,
  Send,
  Trash2,
  X,
  Loader2
} from 'lucide-react';
import Link from 'next/link';
import { useToast } from '@/hooks/use-toast';
import { AssetSelectorModal } from '@/components/AssetSelectorModal';
import { GuidelineSelectorModal } from '@/components/GuidelineSelectorModal';
import { DeleteCampaignDialog } from '@/components/DeleteCampaignDialog';
import { EvaluationProgressModal } from '@/components/EvaluationProgressModal';
import { useRouter } from 'next/navigation';

const getStatusIcon = (status: CampaignStatus) => {
  switch (status) {
    case CampaignStatus.DRAFT:
      return <AlertCircle className="h-4 w-4" />;
    case CampaignStatus.PENDING_APPROVAL:
      return <Clock className="h-4 w-4" />;
    case CampaignStatus.APPROVED:
      return <CheckCircle className="h-4 w-4" />;
    case CampaignStatus.REJECTED:
      return <XCircle className="h-4 w-4" />;
    default:
      return null;
  }
};

const getStatusColor = (status: CampaignStatus) => {
  switch (status) {
    case CampaignStatus.DRAFT:
      return 'secondary';
    case CampaignStatus.PENDING_APPROVAL:
      return 'outline';
    case CampaignStatus.APPROVED:
      return 'default';
    case CampaignStatus.REJECTED:
      return 'destructive';
    default:
      return 'secondary';
  }
};

export default function CampaignDetailPage() {
  const params = useParams();
  const campaignId = params.id as string;
  const { toast } = useToast();
  const router = useRouter();

  const [campaign, setCampaign] = useState<Campaign | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [isAssetModalOpen, setIsAssetModalOpen] = useState(false);
  const [isAddingAssets, setIsAddingAssets] = useState(false);
  const [isGuidelineModalOpen, setIsGuidelineModalOpen] = useState(false);
  const [isAddingGuidelines, setIsAddingGuidelines] = useState(false);
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [isUnpublishing, setIsUnpublishing] = useState(false);
  const [removingAssetId, setRemovingAssetId] = useState<string | null>(null);
  const [removingGuidelineId, setRemovingGuidelineId] = useState<string | null>(null);
  const [evaluationReportId, setEvaluationReportId] = useState<string | null>(null);
  const [isEvaluationModalOpen, setIsEvaluationModalOpen] = useState(false);
  const [latestReport, setLatestReport] = useState<any>(null);
  const [activeEvaluationStatus, setActiveEvaluationStatus] = useState<'idle' | 'running' | 'completed'>('idle');
  const [selectedAsset, setSelectedAsset] = useState<AssetGroup | null>(null);
  const [allGuidelines, setAllGuidelines] = useState<Guideline[]>([]);

  useEffect(() => {
    if (campaignId) {
      fetchCampaign();
      fetchLatestReport();
      fetchAllGuidelines();
    }
  }, [campaignId]);

  // Monitor evaluation status if modal is closed but evaluation is running
  useEffect(() => {
    if (activeEvaluationStatus === 'running' && evaluationReportId && !isEvaluationModalOpen) {
      const checkInterval = setInterval(async () => {
        try {
          const report = await campaignsAPI.getReport(evaluationReportId);
          if (report.status === 'COMPLETED' || report.status === 'FAILED') {
            console.log('Background check: Evaluation finished, resetting status');
            setActiveEvaluationStatus('idle');
            setEvaluationReportId(null);
            if (report.status === 'COMPLETED' && report.result) {
              setLatestReport(report.result);
            }
            clearInterval(checkInterval);
          }
        } catch (error) {
          console.error('Failed to check evaluation status:', error);
        }
      }, 5000); // Check every 5 seconds when modal is closed

      return () => clearInterval(checkInterval);
    }
  }, [activeEvaluationStatus, evaluationReportId, isEvaluationModalOpen]);

  const fetchCampaign = async () => {
    try {
      setIsLoading(true);
      setError(null);
      const data = await campaignsAPI.getCampaign(campaignId);
      setCampaign(data);
    } catch (error) {
      console.error('Failed to fetch campaign:', error);
      setError(error instanceof Error ? error.message : 'Failed to load campaign');
      toast({
        variant: 'destructive',
        title: 'Error',
        description: 'Failed to load campaign details'
      });
    } finally {
      setIsLoading(false);
    }
  };

  const fetchLatestReport = async () => {
    try {
      const reports = await campaignsAPI.listCampaignReports(campaignId);
      if (reports && reports.length > 0) {
        // Get the latest completed report
        const completedReports = reports.filter(r => r.status === 'COMPLETED' && r.result);
        if (completedReports.length > 0) {
          setLatestReport(completedReports[0]);
        }
      }
    } catch (error) {
      // Silent fail - reports are optional
      console.log('No reports found for campaign');
    }
  };

  const fetchAllGuidelines = async () => {
    try {
      const data = await guidelinesAPI.listGuidelines();
      setAllGuidelines(data);
    } catch (error) {
      console.error('Error fetching guidelines:', error);
    }
  };

  const handleEvaluate = async () => {
    if (!campaign) return;

    // If evaluation is already running, just open the modal
    if (activeEvaluationStatus === 'running' && evaluationReportId) {
      setIsEvaluationModalOpen(true);
      return;
    }

    setIsEvaluating(true);
    try {
      const report = await campaignsAPI.evaluateCampaign(campaign.campaign_id);
      setEvaluationReportId(report.report_id);
      setActiveEvaluationStatus('running');
      setIsEvaluationModalOpen(true);
      toast({
        title: 'Evaluation Started',
        description: 'Your campaign is being evaluated. This may take a few minutes.'
      });
    } catch (error) {
      console.error('Failed to evaluate campaign:', error);
      toast({
        variant: 'destructive',
        title: 'Error',
        description: error instanceof Error ? error.message : 'Failed to start evaluation'
      });
    } finally {
      setIsEvaluating(false);
    }
  };

  const handleEvaluationComplete = useCallback((result: any) => {
    console.log('Evaluation completed, resetting status to idle');
    // Update the latest report with the new result
    setLatestReport(result);
    setActiveEvaluationStatus('idle'); // Reset to idle when evaluation completes
    setEvaluationReportId(null); // Clear the active evaluation
    // Don't fetch immediately to avoid race conditions
    // The data is already available from the evaluation result
  }, []);

  const handleEvaluationFailed = useCallback(() => {
    console.log('Evaluation failed, resetting status to idle');
    // Reset status when evaluation fails
    setActiveEvaluationStatus('idle');
    setEvaluationReportId(null);
  }, []);

  const handleSubmit = async () => {
    if (!campaign) return;

    setIsSubmitting(true);
    try {
      const updated = await campaignsAPI.submitCampaign(campaign.campaign_id);
      setCampaign(updated);
      toast({
        title: 'Success',
        description: 'Campaign submitted for approval'
      });
    } catch (error) {
      console.error('Failed to submit campaign:', error);
      toast({
        variant: 'destructive',
        title: 'Error',
        description: 'Failed to submit campaign'
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleAddAssets = async (selectedAssets: AssetGroup[]) => {
    if (!campaign) return;

    setIsAddingAssets(true);
    try {
      // Combine existing asset IDs with new ones
      const selectedAssetIds = selectedAssets.map(a => a.id);
      const updatedAssetIds = [...(campaign.asset_ids || []), ...selectedAssetIds];

      const updated = await campaignsAPI.updateCampaign(campaign.campaign_id, {
        asset_ids: updatedAssetIds,
      });

      setCampaign(updated);
      toast({
        title: 'Success',
        description: `Added ${selectedAssets.length} asset${selectedAssets.length !== 1 ? 's' : ''} to campaign`
      });
    } catch (error) {
      console.error('Failed to add assets:', error);
      toast({
        variant: 'destructive',
        title: 'Error',
        description: 'Failed to add assets to campaign'
      });
    } finally {
      setIsAddingAssets(false);
    }
  };

  const handleAddGuidelines = async (selectedGuidelines: Guideline[]) => {
    if (!campaign) return;

    setIsAddingGuidelines(true);
    try {
      // Combine existing guidelines with new ones
      const updatedGuidelines = [...(campaign.guidelines || []), ...selectedGuidelines];

      const updated = await campaignsAPI.updateCampaign(campaign.campaign_id, {
        guidelines: updatedGuidelines,
      });

      setCampaign(updated);
      toast({
        title: 'Success',
        description: `Added ${selectedGuidelines.length} guideline${selectedGuidelines.length !== 1 ? 's' : ''} to campaign`
      });
    } catch (error) {
      console.error('Failed to add guidelines:', error);
      toast({
        variant: 'destructive',
        title: 'Error',
        description: 'Failed to add guidelines to campaign'
      });
    } finally {
      setIsAddingGuidelines(false);
    }
  };

  const handleDeleteCampaign = async () => {
    if (!campaign) return;

    setIsDeleting(true);
    try {
      await campaignsAPI.deleteCampaign(campaign.campaign_id);
      toast({
        title: 'Success',
        description: 'Campaign deleted successfully'
      });
      // Redirect to campaigns list
      router.push('/dashboard/campaigns');
    } catch (error) {
      console.error('Failed to delete campaign:', error);
      toast({
        variant: 'destructive',
        title: 'Error',
        description: 'Failed to delete campaign'
      });
      setIsDeleting(false);
    }
  };

  const handleUnpublish = async () => {
    if (!campaign) return;

    setIsUnpublishing(true);
    try {
      const updated = await campaignsAPI.unpublishCampaign(campaign.campaign_id);
      setCampaign(updated);
      toast({
        title: 'Success',
        description: 'Campaign unpublished and set back to draft'
      });
    } catch (error) {
      console.error('Failed to unpublish campaign:', error);
      toast({
        variant: 'destructive',
        title: 'Error',
        description: 'Failed to unpublish campaign'
      });
    } finally {
      setIsUnpublishing(false);
    }
  };

  const handleRemoveAsset = async (assetId: string) => {
    if (!campaign) return;

    setRemovingAssetId(assetId);
    try {
      const updatedAssetIds = campaign.asset_ids?.filter(id => id !== assetId) || [];
      const updated = await campaignsAPI.updateCampaign(campaign.campaign_id, {
        asset_ids: updatedAssetIds
      });
      setCampaign(updated);
      toast({
        title: 'Success',
        description: 'Asset removed from campaign'
      });
    } catch (error) {
      console.error('Failed to remove asset:', error);
      toast({
        variant: 'destructive',
        title: 'Error',
        description: 'Failed to remove asset'
      });
    } finally {
      setRemovingAssetId(null);
    }
  };

  const handleRemoveGuideline = async (guidelineId: string) => {
    if (!campaign) return;

    setRemovingGuidelineId(guidelineId);
    try {
      const updatedGuidelines = campaign.guidelines?.filter(g => g.guideline_id !== guidelineId) || [];
      const updated = await campaignsAPI.updateCampaign(campaign.campaign_id, {
        guidelines: updatedGuidelines
      });
      setCampaign(updated);
      toast({
        title: 'Success',
        description: 'Guideline removed from campaign'
      });
    } catch (error) {
      console.error('Failed to remove guideline:', error);
      toast({
        variant: 'destructive',
        title: 'Error',
        description: 'Failed to remove guideline'
      });
    } finally {
      setRemovingGuidelineId(null);
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-12">
        <p className="text-muted-foreground">Loading campaign...</p>
      </div>
    );
  }

  if (error || !campaign) {
    return (
      <div className="space-y-6">
        <div className="flex items-center gap-4">
          <Button variant="outline" size="icon" asChild>
            <Link href="/dashboard/campaigns"><ArrowLeft /></Link>
          </Button>
          <div>
            <h1 className="text-3xl font-bold font-headline tracking-tight">Campaign Not Found</h1>
            <p className="text-muted-foreground">
              {error || 'The campaign you are looking for does not exist.'}
            </p>
          </div>
        </div>
        <Card className="py-12">
          <CardContent className="text-center">
            <AlertCircle className="h-12 w-12 mx-auto text-destructive mb-4" />
            <h3 className="text-lg font-semibold mb-2">Unable to load campaign</h3>
            <p className="text-muted-foreground mb-4">{error || 'Campaign not found'}</p>
            <Button asChild>
              <Link href="/dashboard/campaigns">Back to Campaigns</Link>
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <Button variant="outline" size="icon" asChild>
            <Link href="/dashboard/campaigns"><ArrowLeft /></Link>
          </Button>
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-3xl font-bold font-headline tracking-tight">{campaign.name}</h1>
              <Badge variant={getStatusColor(campaign.campaign_status) as any} className="flex items-center gap-1">
                {getStatusIcon(campaign.campaign_status)}
                {campaign.campaign_status.replace('_', ' ')}
              </Badge>
            </div>
            <p className="text-muted-foreground">{campaign.description}</p>
          </div>
        </div>
        <div className="flex gap-2">
          <Button
            variant="destructive"
            size="icon"
            onClick={() => setIsDeleteDialogOpen(true)}
            disabled={isDeleting}
            title="Delete Campaign"
          >
            <Trash2 className="h-4 w-4" />
          </Button>
          {(campaign.campaign_status === CampaignStatus.PENDING_APPROVAL ||
            campaign.campaign_status === CampaignStatus.APPROVED) && (
            <Button
              variant="outline"
              onClick={handleUnpublish}
              disabled={isUnpublishing}
            >
              {isUnpublishing ? 'Unpublishing...' : 'Unpublish to Draft'}
            </Button>
          )}
          {campaign.campaign_status === CampaignStatus.DRAFT && (
            <>
              <Button
                variant="default"
                onClick={handleEvaluate}
                disabled={isEvaluating || (!campaign.assets?.length || !campaign.guidelines?.length) && activeEvaluationStatus !== 'running'}
                className={activeEvaluationStatus === 'running' ? "bg-green-600 hover:bg-green-700 animate-pulse" : "bg-blue-600 hover:bg-blue-700"}
              >
                {activeEvaluationStatus === 'running' ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Evaluation in Progress...
                  </>
                ) : (
                  <>
                    <Play className="mr-2 h-4 w-4" />
                    {isEvaluating ? 'Starting...' : latestReport ? 'Re-Run Evaluation' : 'Run Evaluation'}
                  </>
                )}
              </Button>
              <Button
                onClick={handleSubmit}
                disabled={isSubmitting}
              >
                <Send className="mr-2 h-4 w-4" />
                {isSubmitting ? 'Submitting...' : 'Submit for Approval'}
              </Button>
            </>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-medium text-muted-foreground">Campaign Details</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex items-center">
              <Folder className="mr-3 h-5 w-5 text-muted-foreground" />
              <div>
                <strong className="block text-sm">Campaign ID</strong>
                <span className="text-sm text-muted-foreground font-mono">{campaign.campaign_id.slice(0, 8)}...</span>
              </div>
            </div>
            <div className="flex items-center">
              <Calendar className="mr-3 h-5 w-5 text-muted-foreground" />
              <div>
                <strong className="block text-sm">Created</strong>
                <span className="text-sm text-muted-foreground">
                  {new Date(campaign.created_at).toLocaleDateString()}
                </span>
              </div>
            </div>
            <div className="flex items-center">
              <Clock className="mr-3 h-5 w-5 text-muted-foreground" />
              <div>
                <strong className="block text-sm">Last Updated</strong>
                <span className="text-sm text-muted-foreground">
                  {new Date(campaign.last_updated).toLocaleDateString()}
                </span>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-medium text-muted-foreground">Assets</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex items-center justify-between">
              <div className="flex items-center">
                <FileText className="mr-3 h-5 w-5 text-primary" />
                <div>
                  <strong className="block text-2xl">{campaign.assets?.length || 0}</strong>
                  <span className="text-sm text-muted-foreground">Total Assets</span>
                </div>
              </div>
              <Button
                size="sm"
                onClick={() => setIsAssetModalOpen(true)}
                disabled={isAddingAssets}
              >
                <PlusCircle className="mr-1 h-4 w-4" />
                Add
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-medium text-muted-foreground">Guidelines</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex items-center justify-between">
              <div className="flex items-center">
                <ShieldCheck className="mr-3 h-5 w-5 text-primary" />
                <div>
                  <strong className="block text-2xl">{campaign.guidelines?.length || 0}</strong>
                  <span className="text-sm text-muted-foreground">Active Guidelines</span>
                </div>
              </div>
              <Button
                size="sm"
                onClick={() => setIsGuidelineModalOpen(true)}
                disabled={isAddingGuidelines}
              >
                <PlusCircle className="mr-1 h-4 w-4" />
                Add
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>

      {campaign.additional_guidance && (
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Additional Guidance</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-muted-foreground">{campaign.additional_guidance}</p>
          </CardContent>
        </Card>
      )}

      {/* Latest Evaluation Results */}
      {latestReport && latestReport.result && (
        <Card className="border-primary/20 bg-primary/5">
          <CardHeader>
            <CardTitle className="text-lg flex items-center gap-2">
              <CheckCircle className="h-5 w-5 text-green-500" />
              Latest Evaluation Results
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-6">
            {/* Summary Statistics */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="text-center p-4 bg-background rounded-lg">
                <p className="text-sm text-muted-foreground mb-1">Overall Score</p>
                <p className="text-3xl font-bold">
                  {(latestReport.result.mean_score * 100).toFixed(1)}%
                </p>
                <Badge
                  variant={latestReport.result.mean_score >= 0.7 ? "default" : latestReport.result.mean_score >= 0.5 ? "secondary" : "destructive"}
                  className="mt-2"
                >
                  {latestReport.result.mean_score >= 0.7 ? 'Good' : latestReport.result.mean_score >= 0.5 ? 'Fair' : 'Needs Improvement'}
                </Badge>
              </div>
              <div className="text-center p-4 bg-background rounded-lg">
                <p className="text-sm text-muted-foreground mb-1">Assets Evaluated</p>
                <p className="text-3xl font-bold">{latestReport.result.results?.length || 0}</p>
                <p className="text-xs text-muted-foreground mt-2">Total Assets</p>
              </div>
              <div className="text-center p-4 bg-background rounded-lg">
                <p className="text-sm text-muted-foreground mb-1">Guidelines Applied</p>
                <p className="text-3xl font-bold">{campaign.guidelines?.length || 0}</p>
                <p className="text-xs text-muted-foreground mt-2">Active Guidelines</p>
              </div>
            </div>

            {/* Detailed Asset Results */}
            {latestReport.result.results && latestReport.result.results.length > 0 && (
              <div className="space-y-4">
                <h3 className="text-sm font-semibold">Detailed Asset Evaluation</h3>
                <div className="space-y-3">
                  {latestReport.result.results.map((result: any, idx: number) => {
                    const asset = campaign.assets?.find(a => a.id === result.asset_id);
                    return (
                      <Card key={result.asset_id || idx} className="overflow-hidden">
                        <CardContent className="p-4">
                          <div className="flex items-start justify-between mb-3">
                            <div className="flex-1">
                              <div className="flex items-center gap-2 mb-1">
                                <FileText className="h-4 w-4 text-muted-foreground" />
                                <span className="font-medium text-sm">
                                  {asset?.name || `Asset ${idx + 1}`}
                                </span>
                                {asset?.category && (
                                  <Badge variant="outline" className="text-xs">
                                    {asset.category}
                                  </Badge>
                                )}
                              </div>
                              {result.description && (
                                <p className="text-xs text-muted-foreground line-clamp-2">
                                  {result.description}
                                </p>
                              )}
                            </div>
                            <Badge
                              variant={result.final_score >= 0.7 ? "default" : result.final_score >= 0.5 ? "secondary" : "destructive"}
                              className="ml-2"
                            >
                              {(result.final_score * 100).toFixed(0)}%
                            </Badge>
                          </div>

                          {/* Guideline Verdicts */}
                          {result.guideline_verdicts && result.guideline_verdicts.length > 0 && (
                            <div className="space-y-2 border-t pt-3">
                              <p className="text-xs font-medium text-muted-foreground">Guideline Scores:</p>
                              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                                {result.guideline_verdicts.map((verdict: any) => {
                                  const guideline = campaign.guidelines?.find(g => g.guideline_id === verdict.guideline_id);
                                  return (
                                    <div key={verdict.guideline_id} className="flex items-center justify-between p-2 bg-muted/50 rounded-md">
                                      <div className="flex items-center gap-2 flex-1 min-w-0">
                                        <ShieldCheck className="h-3 w-3 text-muted-foreground flex-shrink-0" />
                                        <span className="text-xs truncate">
                                          {guideline?.name || 'Prompt Adherence and General Quality'}
                                        </span>
                                      </div>
                                      <div className="flex items-center gap-1">
                                        <div className={`h-2 w-2 rounded-full ${
                                          verdict.mean_score >= 0.7 ? 'bg-green-500' :
                                          verdict.mean_score >= 0.5 ? 'bg-yellow-500' : 'bg-red-500'
                                        }`} />
                                        <span className="text-xs font-medium">
                                          {(verdict.mean_score * 100).toFixed(0)}%
                                        </span>
                                      </div>
                                    </div>
                                  );
                                })}
                              </div>

                              {/* Criterion Details (collapsed by default) */}
                              {result.guideline_verdicts.some((v: any) => v.verdicts?.length > 0) && (
                                <details className="mt-2">
                                  <summary className="text-xs text-muted-foreground cursor-pointer hover:text-foreground">
                                    View detailed criteria results
                                  </summary>
                                  <div className="mt-2 space-y-3">
                                    {result.guideline_verdicts.map((verdict: any) =>
                                      verdict.verdicts?.length > 0 && (
                                        <div key={verdict.guideline_id} className="space-y-2">
                                          <p className="text-xs font-medium text-muted-foreground">
                                            {campaign.guidelines?.find(g => g.guideline_id === verdict.guideline_id)?.name || 'Prompt Adherence and General Quality'}:
                                          </p>
                                          <div className="pl-3 space-y-2">
                                            {verdict.verdicts.map((criterionVerdict: any, cidx: number) => (
                                              <div key={cidx} className="p-2 bg-muted/30 rounded-md">
                                                <div className="flex items-start gap-2">
                                                  <div className="mt-0.5">
                                                    {criterionVerdict.verdict?.toLowerCase() === 'yes'
                                                      ? <CheckCircle className="h-4 w-4 text-green-600" />
                                                      : (criterionVerdict.verdict?.toLowerCase() === 'no'
                                                        ? <XCircle className="h-4 w-4 text-red-600" />
                                                        : <MinusCircle className="h-4 w-4 text-gray-500" />)
                                                    }
                                                  </div>
                                                  <div className="flex-1 space-y-1">
                                                    <p className="text-xs font-medium">
                                                      {criterionVerdict.question}
                                                    </p>
                                                    {criterionVerdict.justification && (
                                                      <p className="text-xs text-muted-foreground italic">
                                                        Justification: {criterionVerdict.justification}
                                                      </p>
                                                    )}
                                                    <div className="flex items-center gap-2 text-xs">
                                                      <span className="text-muted-foreground">Expected: {criterionVerdict.gt_answer}</span>
                                                      <span className="text-muted-foreground">•</span>
                                                      <span className="text-muted-foreground">Actual: {criterionVerdict.verdict}</span>
                                                    </div>
                                                  </div>
                                                </div>
                                              </div>
                                            ))}
                                          </div>
                                        </div>
                                      )
                                    )}
                                  </div>
                                </details>
                              )}
                            </div>
                          )}
                        </CardContent>
                      </Card>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Evaluation Timestamp */}
            <div className="flex items-center justify-between text-xs text-muted-foreground pt-2 border-t">
              <span>Campaign ID: {latestReport.result.campaign_id?.slice(0, 8)}...</span>
              <span>Evaluated on: {new Date(latestReport.updated_at).toLocaleString()}</span>
            </div>
          </CardContent>
        </Card>
      )}

      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-2xl font-bold font-headline">Assets ({campaign.assets?.length || 0})</h2>
          <Button
            onClick={() => setIsAssetModalOpen(true)}
            disabled={isAddingAssets}
          >
            <PlusCircle className="mr-2 h-5 w-5" />
            Add Asset
          </Button>
        </div>

        {campaign.assets && campaign.assets.length > 0 ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-4">
            {campaign.assets.map((assetGroup: AssetGroup) => {
              const thumbnailUrl = assetGroup.active_version?.thumbnail_url;
              const gcsPath = assetGroup.active_version?.gcs_path || '';

              const isVideo =
                gcsPath.endsWith('.mp4') ||
                gcsPath.endsWith('.webm') ||
                gcsPath.endsWith('.mov') ||
                gcsPath.endsWith('.avi');

              const thumbnailIsImage = thumbnailUrl && (
                thumbnailUrl.includes('.jpg') ||
                thumbnailUrl.includes('.jpeg') ||
                thumbnailUrl.includes('.png') ||
                thumbnailUrl.includes('.webp') ||
                !thumbnailUrl.includes('.mp4')
              );

              return (
                <Card
                  key={assetGroup.id}
                  className="overflow-hidden hover:shadow-lg transition-shadow group relative cursor-pointer"
                  onClick={() => setSelectedAsset(assetGroup)}
                >
                  {campaign.campaign_status === CampaignStatus.DRAFT && (
                    <Button
                      className="absolute top-2 right-2 z-10 h-6 w-6 p-0 bg-red-500 hover:bg-red-600"
                      variant="destructive"
                      size="icon"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleRemoveAsset(assetGroup.id);
                      }}
                      disabled={removingAssetId === assetGroup.id}
                      title="Remove from campaign"
                    >
                      {removingAssetId === assetGroup.id ? (
                        <div className="animate-spin h-3 w-3 border-2 border-white border-t-transparent rounded-full" />
                      ) : (
                        <X className="h-3 w-3" />
                      )}
                    </Button>
                  )}
                  <div className="relative aspect-video bg-muted">
                    {thumbnailUrl ? (
                      isVideo && !thumbnailIsImage ? (
                        // For videos where thumbnail is also a video file, use video element
                        <>
                          <video
                            src={thumbnailUrl}
                            className="w-full h-full object-cover"
                            muted
                            playsInline
                            onLoadedData={(e) => {
                              // Capture first frame
                              const video = e.target as HTMLVideoElement;
                              video.currentTime = 0;
                            }}
                          />
                          <div className="absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2 pointer-events-none">
                            <div className="bg-white/90 backdrop-blur-sm rounded-full p-3 shadow-lg group-hover:scale-110 transition-transform">
                              <Play className="h-6 w-6 text-gray-900 fill-gray-900 ml-0.5" />
                            </div>
                          </div>
                        </>
                      ) : (
                        // For images or video thumbnails that are images
                        <>
                          <Image
                            src={thumbnailUrl}
                            alt={assetGroup.name}
                            fill
                            sizes="(max-width: 640px) 100vw, (max-width: 768px) 50vw, (max-width: 1024px) 33vw, (max-width: 1280px) 25vw, 20vw"
                            className="object-cover transition-transform group-hover:scale-105"
                          />
                          {isVideo && (
                            <div className="absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2 pointer-events-none">
                              <div className="bg-white/90 backdrop-blur-sm rounded-full p-3 shadow-lg group-hover:scale-110 transition-transform">
                                <Play className="h-6 w-6 text-gray-900 fill-gray-900 ml-0.5" />
                              </div>
                            </div>
                          )}
                        </>
                      )
                    ) : (
                      <div className="flex items-center justify-center h-full bg-gray-200">
                        <FileText className="h-12 w-12 text-muted-foreground" />
                      </div>
                    )}
                  </div>
                <div className="p-3">
                  <h3 className="font-semibold truncate">{assetGroup.name}</h3>
                  <p className="text-xs text-muted-foreground mt-1">
                    Category: {assetGroup.category}
                  </p>
                  <div className="flex items-center justify-between mt-2">
                    <Badge variant="secondary" className="text-xs">
                      v{assetGroup.versions?.length || 1}
                    </Badge>
                    <span className="text-xs text-muted-foreground">
                      {new Date(assetGroup.created_at).toLocaleDateString()}
                    </span>
                  </div>
                </div>
              </Card>
              );
            })}
          </div>
        ) : (
          <Card className="py-12">
            <CardContent className="text-center">
              <FileText className="h-12 w-12 mx-auto text-muted-foreground mb-4" />
              <h3 className="text-lg font-semibold mb-2">No assets yet</h3>
              <p className="text-muted-foreground mb-4">Add assets to this campaign to evaluate brand alignment.</p>
              <Button
                onClick={() => setIsAssetModalOpen(true)}
                disabled={isAddingAssets}
              >
                <PlusCircle className="mr-2 h-4 w-4" />
                Add First Asset
              </Button>
            </CardContent>
          </Card>
        )}
      </div>

      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-2xl font-bold font-headline">Guidelines ({campaign.guidelines?.length || 0})</h2>
          <Button
            onClick={() => setIsGuidelineModalOpen(true)}
            disabled={isAddingGuidelines}
          >
            <PlusCircle className="mr-2 h-5 w-5" />
            Add Guideline
          </Button>
        </div>

        {campaign.guidelines && campaign.guidelines.length > 0 ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
            {campaign.guidelines.map((guideline) => (
              <Card key={guideline.guideline_id} className="hover:shadow-lg transition-shadow relative">
                {campaign.campaign_status === CampaignStatus.DRAFT && (
                  <Button
                    className="absolute top-2 right-2 z-10 h-6 w-6 p-0 bg-red-500 hover:bg-red-600"
                    variant="destructive"
                    size="icon"
                    onClick={() => handleRemoveGuideline(guideline.guideline_id)}
                    disabled={removingGuidelineId === guideline.guideline_id}
                    title="Remove from campaign"
                  >
                    {removingGuidelineId === guideline.guideline_id ? (
                      <div className="animate-spin h-3 w-3 border-2 border-white border-t-transparent rounded-full" />
                    ) : (
                      <X className="h-3 w-3" />
                    )}
                  </Button>
                )}
                <CardHeader className="pr-10">
                  <CardTitle className="flex items-center gap-2">
                    <ShieldCheck className="h-5 w-5 text-primary" />
                    {guideline.name}
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-sm text-muted-foreground line-clamp-2">{guideline.description}</p>
                  {guideline.applicable_categories && guideline.applicable_categories.length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-3">
                      {guideline.applicable_categories.slice(0, 3).map((category) => (
                        <Badge key={category} variant="secondary" className="text-xs">
                          {category}
                        </Badge>
                      ))}
                      {guideline.applicable_categories.length > 3 && (
                        <Badge variant="secondary" className="text-xs">
                          +{guideline.applicable_categories.length - 3}
                        </Badge>
                      )}
                    </div>
                  )}
                  {guideline.criteria && (
                    <p className="text-xs text-muted-foreground mt-3">
                      {guideline.criteria.length} evaluation criteria
                    </p>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        ) : (
          <Card className="py-12">
            <CardContent className="text-center">
              <ShieldCheck className="h-12 w-12 mx-auto text-muted-foreground mb-4" />
              <h3 className="text-lg font-semibold mb-2">No guidelines yet</h3>
              <p className="text-muted-foreground mb-4">Add brand guidelines to evaluate assets against.</p>
              <Button
                onClick={() => setIsGuidelineModalOpen(true)}
                disabled={isAddingGuidelines}
              >
                <PlusCircle className="mr-2 h-4 w-4" />
                Add First Guideline
              </Button>
            </CardContent>
          </Card>
        )}
      </div>

      {/* Asset Selector Modal */}
      <AssetSelectorModal
        isOpen={isAssetModalOpen}
        onClose={() => setIsAssetModalOpen(false)}
        onSelectAssets={handleAddAssets}
        existingAssetIds={campaign?.assets?.map(a => a.id) || []}
        campaignId={campaignId}
      />

      {/* Guideline Selector Modal */}
      <GuidelineSelectorModal
        isOpen={isGuidelineModalOpen}
        onClose={() => setIsGuidelineModalOpen(false)}
        onSelectGuidelines={handleAddGuidelines}
        existingGuidelineIds={campaign?.guidelines?.map(g => g.guideline_id) || []}
        campaignId={campaignId}
      />

      {/* Delete Campaign Dialog */}
      <DeleteCampaignDialog
        isOpen={isDeleteDialogOpen}
        onClose={() => setIsDeleteDialogOpen(false)}
        onConfirm={handleDeleteCampaign}
        campaignName={campaign?.name || ''}
        isDeleting={isDeleting}
      />

      {/* Evaluation Progress Modal */}
      <EvaluationProgressModal
        isOpen={isEvaluationModalOpen}
        onClose={() => {
          setIsEvaluationModalOpen(false);
          // Note: The status reset is handled by onEvaluationComplete/onEvaluationFailed
          // We only need to handle the modal visibility here
        }}
        reportId={evaluationReportId}
        onEvaluationComplete={handleEvaluationComplete}
        onEvaluationFailed={handleEvaluationFailed}
        campaignName={campaign?.name}
      />

      {/* Asset Modal */}
      <AssetModal
        asset={selectedAsset}
        guidelines={allGuidelines}
        onClose={() => setSelectedAsset(null)}
        onAssetUpdate={(updatedAsset) => {
          // Update the asset in the campaign
          if (campaign) {
            const updatedAssets = campaign.assets?.map(a =>
              a.id === updatedAsset.id ? updatedAsset : a
            );
            setCampaign({ ...campaign, assets: updatedAssets });
          }
        }}
        isEditMode={false}
      />
    </div>
  );
}
