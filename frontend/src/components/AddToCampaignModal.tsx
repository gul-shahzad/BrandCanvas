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
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Label } from '@/components/ui/label';
import { useToast } from '@/hooks/use-toast';
import { campaignsAPI } from '@/lib/api/campaigns';
import type { Campaign, AssetGroup } from '@/lib/types';

interface AddToCampaignModalProps {
  isOpen: boolean;
  onClose: () => void;
  asset: AssetGroup | null;
}

export function AddToCampaignModal({ isOpen, onClose, asset }: AddToCampaignModalProps) {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [selectedCampaignId, setSelectedCampaignId] = useState<string>('');
  const [isLoading, setIsLoading] = useState(false);
  const [isAddingAsset, setIsAddingAsset] = useState(false);
  const { toast } = useToast();

  useEffect(() => {
    if (isOpen) {
      fetchCampaigns();
    }
  }, [isOpen]);

  const fetchCampaigns = async () => {
    setIsLoading(true);
    try {
      const data = await campaignsAPI.listCampaigns();
      // Filter to only show DRAFT campaigns that can be edited
      const editableCampaigns = data.filter(c => c.campaign_status === 'DRAFT');
      setCampaigns(editableCampaigns);
    } catch (error) {
      console.error('Error fetching campaigns:', error);
      toast({
        title: 'Error',
        description: 'Failed to load campaigns',
        variant: 'destructive',
      });
    } finally {
      setIsLoading(false);
    }
  };

  const handleAddToCampaign = async () => {
    if (!selectedCampaignId || !asset) return;

    setIsAddingAsset(true);
    try {
      const selectedCampaign = campaigns.find(c => c.campaign_id === selectedCampaignId);
      if (!selectedCampaign) return;

      // Check if asset is already in the campaign
      if (selectedCampaign.asset_ids.includes(asset.id)) {
        toast({
          title: 'Info',
          description: 'This asset is already in the selected campaign',
        });
        handleClose();
        return;
      }

      // Add the asset to the campaign
      const updatedAssetIds = [...selectedCampaign.asset_ids, asset.id];
      
      await campaignsAPI.updateCampaign(selectedCampaignId, {
        name: selectedCampaign.name,
        description: selectedCampaign.description,
        additional_guidance: selectedCampaign.additional_guidance,
        asset_ids: updatedAssetIds,
        guidelines: selectedCampaign.guidelines,
      });

      toast({
        title: 'Success',
        description: `Asset added to campaign "${selectedCampaign.name}"`,
      });
      
      handleClose();
    } catch (error) {
      console.error('Error adding asset to campaign:', error);
      toast({
        title: 'Error',
        description: 'Failed to add asset to campaign',
        variant: 'destructive',
      });
    } finally {
      setIsAddingAsset(false);
    }
  };

  const handleClose = () => {
    setSelectedCampaignId('');
    onClose();
  };

  return (
    <Dialog open={isOpen} onOpenChange={handleClose}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Add to Campaign</DialogTitle>
          <DialogDescription>
            Select a campaign to add "{asset?.name}" to
          </DialogDescription>
        </DialogHeader>
        
        <div className="space-y-4 py-4">
          <div className="space-y-2">
            <Label htmlFor="campaign">Campaign</Label>
            {isLoading ? (
              <div className="text-sm text-muted-foreground">Loading campaigns...</div>
            ) : campaigns.length === 0 ? (
              <div className="text-sm text-muted-foreground">
                No editable campaigns available. Create a new campaign first or ensure existing campaigns are in DRAFT status.
              </div>
            ) : (
              <Select value={selectedCampaignId} onValueChange={setSelectedCampaignId}>
                <SelectTrigger id="campaign">
                  <SelectValue placeholder="Select a campaign" />
                </SelectTrigger>
                <SelectContent>
                  {campaigns.map((campaign) => (
                    <SelectItem key={campaign.campaign_id} value={campaign.campaign_id}>
                      {campaign.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}
          </div>
        </div>

        <DialogFooter>
          <Button type="button" variant="outline" onClick={handleClose} disabled={isAddingAsset}>
            Cancel
          </Button>
          <Button 
            onClick={handleAddToCampaign} 
            disabled={!selectedCampaignId || isAddingAsset || campaigns.length === 0}
          >
            {isAddingAsset ? 'Adding...' : 'Add to Campaign'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}