'use client';

import { useState, useEffect } from 'react';
import { useParams } from 'next/navigation';
import { Campaign, CampaignStatus, AssetGroup, Guideline } from '@/lib/types';
import { campaignsAPI } from '@/lib/api/campaigns';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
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
  Edit,
  Play,
  Send,
  Trash2,
  X
} from 'lucide-react';
import Link from 'next/link';
import { useToast } from '@/hooks/use-toast';
import { AssetSelectorModal } from '@/components/AssetSelectorModal';
import { GuidelineSelectorModal } from '@/components/GuidelineSelectorModal';
import { DeleteCampaignDialog } from '@/components/DeleteCampaignDialog';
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

  useEffect(() => {
    if (campaignId) {
      fetchCampaign();
    }
  }, [campaignId]);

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

  const handleEvaluate = async () => {
    if (!campaign) return;
    
    setIsEvaluating(true);
    try {
      const result = await campaignsAPI.evaluateCampaign(campaign.campaign_id);
      toast({ 
        title: 'Evaluation Started', 
        description: `Report ID: ${result.report_id}. The evaluation is being processed.` 
      });
      // Could redirect to report page or poll for status
    } catch (error) {
      console.error('Failed to evaluate campaign:', error);
      toast({ 
        variant: 'destructive', 
        title: 'Error', 
        description: 'Failed to start evaluation' 
      });
    } finally {
      setIsEvaluating(false);
    }
  };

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
      // Combine existing assets with new ones
      const updatedAssets = [...(campaign.assets || []), ...selectedAssets];
      
      const updated = await campaignsAPI.updateCampaign(campaign.campaign_id, {
        assets: updatedAssets,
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
      const updatedAssets = campaign.assets?.filter(a => a.id !== assetId) || [];
      const updated = await campaignsAPI.updateCampaign(campaign.campaign_id, {
        assets: updatedAssets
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
                variant="secondary" 
                onClick={handleEvaluate}
                disabled={isEvaluating || !campaign.assets?.length || !campaign.guidelines?.length}
              >
                <Play className="mr-2 h-4 w-4" />
                {isEvaluating ? 'Evaluating...' : 'Run Evaluation'}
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
                <Card key={assetGroup.id} className="overflow-hidden hover:shadow-lg transition-shadow group relative">
                  {campaign.campaign_status === CampaignStatus.DRAFT && (
                    <Button
                      className="absolute top-2 right-2 z-10 h-6 w-6 p-0 bg-red-500 hover:bg-red-600"
                      variant="destructive"
                      size="icon"
                      onClick={() => handleRemoveAsset(assetGroup.id)}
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
    </div>
  );
}