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

import { useState, useEffect } from 'react';
import { AssetGroup } from '@/lib/types';
import { assetsAPI } from '@/lib/api/assets';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Checkbox } from '@/components/ui/checkbox';
import { Badge } from '@/components/ui/badge';
import { useToast } from '@/hooks/use-toast';
import { FileText, Loader2 } from 'lucide-react';
import Image from 'next/image';

interface AssetSelectorModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectAssets: (assets: AssetGroup[]) => void;
  existingAssetIds: string[];
  campaignId: string;
}

export function AssetSelectorModal({
  isOpen,
  onClose,
  onSelectAssets,
  existingAssetIds,
  campaignId,
}: AssetSelectorModalProps) {
  const { toast } = useToast();
  const [availableAssets, setAvailableAssets] = useState<AssetGroup[]>([]);
  const [selectedAssets, setSelectedAssets] = useState<Set<string>>(new Set());
  const [isLoading, setIsLoading] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (isOpen) {
      fetchAvailableAssets();
    }
  }, [isOpen]);

  const fetchAvailableAssets = async () => {
    try {
      setIsLoading(true);
      const assets = await assetsAPI.listAssetGroups();
      
      // Filter out:
      // 1. Assets that are already in this campaign
      // 2. Assets that are assigned to other campaigns (campaign_id exists and is not this campaign)
      const filteredAssets = assets.filter((asset) => {
        // Skip if already in this campaign
        if (existingAssetIds.includes(asset.id)) {
          return false;
        }
        
        // Skip if assigned to another campaign
        if (asset.campaign_id && asset.campaign_id !== campaignId) {
          return false;
        }
        
        return true;
      });
      
      setAvailableAssets(filteredAssets);
    } catch (error) {
      console.error('Failed to fetch assets:', error);
      toast({
        variant: 'destructive',
        title: 'Error',
        description: 'Failed to load available assets',
      });
    } finally {
      setIsLoading(false);
    }
  };

  const handleAssetToggle = (assetId: string) => {
    const newSelected = new Set(selectedAssets);
    if (newSelected.has(assetId)) {
      newSelected.delete(assetId);
    } else {
      newSelected.add(assetId);
    }
    setSelectedAssets(newSelected);
  };

  const handleSubmit = () => {
    const assetsToAdd = availableAssets.filter((asset) =>
      selectedAssets.has(asset.id)
    );
    
    if (assetsToAdd.length === 0) {
      toast({
        variant: 'destructive',
        title: 'No assets selected',
        description: 'Please select at least one asset to add',
      });
      return;
    }

    onSelectAssets(assetsToAdd);
    setSelectedAssets(new Set());
    onClose();
  };

  const handleCancel = () => {
    setSelectedAssets(new Set());
    onClose();
  };

  return (
    <Dialog open={isOpen} onOpenChange={handleCancel}>
      <DialogContent className="max-w-3xl max-h-[80vh]">
        <DialogHeader>
          <DialogTitle>Add Assets to Campaign</DialogTitle>
          <DialogDescription>
            Select assets to add to this campaign. Note: Each asset can only belong to one campaign.
          </DialogDescription>
        </DialogHeader>

        {isLoading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
          </div>
        ) : availableAssets.length === 0 ? (
          <div className="text-center py-8">
            <FileText className="h-12 w-12 mx-auto text-muted-foreground mb-4" />
            <p className="text-muted-foreground">
              No available assets found. All assets may already be assigned to campaigns.
            </p>
          </div>
        ) : (
          <ScrollArea className="h-[400px] pr-4">
            <div className="space-y-4">
              {availableAssets.map((asset) => {
                const hasValidThumbnail =
                  asset.active_version?.thumbnail_url &&
                  !asset.active_version.thumbnail_url.includes('example.com') &&
                  !asset.active_version.thumbnail_url.includes('placeholder');
                
                const isVideo = 
                  asset.active_version?.gcs_path?.endsWith('.mp4') || 
                  asset.active_version?.gcs_path?.endsWith('.webm') ||
                  asset.active_version?.gcs_path?.endsWith('.mov') ||
                  asset.active_version?.gcs_path?.endsWith('.avi');

                return (
                  <div
                    key={asset.id}
                    className="flex items-start space-x-3 p-3 rounded-lg border hover:bg-accent/50 transition-colors"
                  >
                    <Checkbox
                      id={asset.id}
                      checked={selectedAssets.has(asset.id)}
                      onCheckedChange={() => handleAssetToggle(asset.id)}
                    />
                    
                    <div className="flex-1 flex items-start space-x-3">
                      <div className="relative w-20 h-20 rounded-md overflow-hidden bg-muted flex-shrink-0">
                        {hasValidThumbnail ? (
                          isVideo ? (
                            <video
                              src={asset.active_version.thumbnail_url}
                              muted
                              loop
                              playsInline
                              className="w-full h-full object-cover"
                            />
                          ) : (
                            <Image
                              src={asset.active_version.thumbnail_url}
                              alt={asset.name}
                              fill
                              className="object-cover"
                            />
                          )
                        ) : (
                          <div className="flex items-center justify-center h-full">
                            <FileText className="h-8 w-8 text-muted-foreground" />
                          </div>
                        )}
                      </div>
                      
                      <div className="flex-1">
                        <label
                          htmlFor={asset.id}
                          className="font-medium cursor-pointer"
                        >
                          {asset.name}
                        </label>
                        <p className="text-sm text-muted-foreground mt-1">
                          Category: {asset.category}
                        </p>
                        <div className="flex items-center gap-2 mt-2">
                          <Badge variant="secondary" className="text-xs">
                            v{asset.versions?.length || 1}
                          </Badge>
                          <span className="text-xs text-muted-foreground">
                            Created: {new Date(asset.created_at).toLocaleDateString()}
                          </span>
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </ScrollArea>
        )}

        <DialogFooter>
          <Button variant="outline" onClick={handleCancel}>
            Cancel
          </Button>
          <Button
            onClick={handleSubmit}
            disabled={selectedAssets.size === 0 || isSubmitting}
          >
            {isSubmitting ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Adding...
              </>
            ) : (
              `Add ${selectedAssets.size} Asset${selectedAssets.size !== 1 ? 's' : ''}`
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}