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
import Link from 'next/link';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Badge } from '@/components/ui/badge';
import { PlusCircle, Folder, FileText, ShieldCheck, Calendar, AlertCircle, CheckCircle, Clock, XCircle } from 'lucide-react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  DialogDescription,
} from '@/components/ui/dialog';
import { Campaign, CampaignStatus, CampaignCreateRequest } from '@/lib/types';
import { campaignsAPI } from '@/lib/api/campaigns';
import { useToast } from '@/hooks/use-toast';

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

export default function CampaignsPage() {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [isNewCampaignOpen, setIsNewCampaignOpen] = useState(false);
  const [newCampaignName, setNewCampaignName] = useState('');
  const [newCampaignDescription, setNewCampaignDescription] = useState('');
  const [newCampaignGuidance, setNewCampaignGuidance] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [isCreating, setIsCreating] = useState(false);
  const { toast } = useToast();

  // Fetch campaigns on mount
  useEffect(() => {
    fetchCampaigns();
  }, []);

  const fetchCampaigns = async () => {
    try {
      setIsLoading(true);
      const data = await campaignsAPI.listCampaigns();
      setCampaigns(data);
    } catch (error) {
      console.error('Failed to fetch campaigns:', error);
      toast({ variant: 'destructive', title: 'Error', description: 'Failed to load campaigns' });
    } finally {
      setIsLoading(false);
    }
  };

  const handleAddCampaign = async () => {
    if (!newCampaignName || !newCampaignDescription) {
      toast({ variant: 'destructive', title: 'Error', description: 'Please provide campaign name and description' });
      return;
    }

    setIsCreating(true);
    try {
      const newCampaign: CampaignCreateRequest = {
        name: newCampaignName,
        description: newCampaignDescription,
        additional_guidance: newCampaignGuidance || undefined,
      };
      const created = await campaignsAPI.createCampaign(newCampaign);
      setCampaigns(prev => [created, ...prev]);
      setIsNewCampaignOpen(false);
      setNewCampaignName('');
      setNewCampaignDescription('');
      setNewCampaignGuidance('');
      toast({ title: 'Success', description: 'Campaign created successfully' });
    } catch (error) {
      console.error('Failed to create campaign:', error);
      toast({ variant: 'destructive', title: 'Error', description: 'Failed to create campaign' });
    } finally {
      setIsCreating(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold font-headline tracking-tight">Campaigns</h1>
          <p className="text-muted-foreground">Organize your assets into campaigns for brand alignment evaluation.</p>
        </div>
        <Button size="lg" onClick={() => setIsNewCampaignOpen(true)}>
          <PlusCircle className="mr-2 h-5 w-5" />
          New Campaign
        </Button>
      </div>

      {isLoading ? (
        <div className="flex items-center justify-center py-12">
          <p className="text-muted-foreground">Loading campaigns...</p>
        </div>
      ) : campaigns.length === 0 ? (
        <Card className="py-12">
          <CardContent className="text-center">
            <Folder className="h-12 w-12 mx-auto text-muted-foreground mb-4" />
            <h3 className="text-lg font-semibold mb-2">No campaigns yet</h3>
            <p className="text-muted-foreground mb-4">Create your first campaign to start organizing assets and evaluating brand alignment.</p>
            <Button onClick={() => setIsNewCampaignOpen(true)}>
              <PlusCircle className="mr-2 h-4 w-4" />
              Create Campaign
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {campaigns.map(campaign => (
            <Link key={campaign.campaign_id} href={`/dashboard/campaigns/${campaign.campaign_id}`} className="block">
              <Card className="flex flex-col h-full hover:shadow-lg transition-shadow">
                <CardHeader className="pb-3">
                  <div className="flex flex-col gap-2">
                    <CardTitle className="flex items-center gap-2 pr-2">
                      <Folder className="h-5 w-5 text-primary flex-shrink-0" />
                      <span className="truncate">{campaign.name}</span>
                    </CardTitle>
                    <Badge variant={getStatusColor(campaign.campaign_status) as any} className="flex items-center gap-1 self-start">
                      {getStatusIcon(campaign.campaign_status)}
                      <span className="text-xs">{campaign.campaign_status.replace('_', ' ')}</span>
                    </Badge>
                  </div>
                </CardHeader>
                <CardContent className="flex-1 space-y-4">
                  <p className="text-sm text-muted-foreground min-h-[40px] line-clamp-2">{campaign.description}</p>
                  <div className="text-sm space-y-2">
                    <div className="flex items-center gap-2">
                      <FileText className="h-4 w-4 text-muted-foreground" />
                      <span className="text-muted-foreground">Assets:</span>
                      <span className="font-medium">{campaign.assets?.length || 0}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <ShieldCheck className="h-4 w-4 text-muted-foreground" />
                      <span className="text-muted-foreground">Guidelines:</span>
                      <span className="font-medium">{campaign.guidelines?.length || 0}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <Calendar className="h-4 w-4 text-muted-foreground" />
                      <span className="text-muted-foreground">Updated:</span>
                      <span className="font-medium">
                        {new Date(campaign.last_updated).toLocaleDateString()}
                      </span>
                    </div>
                  </div>
                  {campaign.additional_guidance && (
                    <div className="pt-2 border-t">
                      <p className="text-xs text-muted-foreground line-clamp-2">
                        <span className="font-medium">Additional guidance:</span> {campaign.additional_guidance}
                      </p>
                    </div>
                  )}
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      )}

      <Dialog open={isNewCampaignOpen} onOpenChange={setIsNewCampaignOpen}>
        <DialogContent className="sm:max-w-[500px]">
          <DialogHeader>
            <DialogTitle>Create New Campaign</DialogTitle>
            <DialogDescription>
              Create a new campaign to organize and evaluate your brand assets.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div className="space-y-2">
              <label className="text-sm font-medium">Campaign Name *</label>
              <Input
                placeholder="e.g., Summer 2024 Marketing"
                value={newCampaignName}
                onChange={(e) => setNewCampaignName(e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium">Description *</label>
              <Textarea
                placeholder="Describe the campaign's goals and scope..."
                value={newCampaignDescription}
                onChange={(e) => setNewCampaignDescription(e.target.value)}
                rows={3}
              />
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium">Additional Guidance (optional)</label>
              <Textarea
                placeholder="Any specific brand requirements or constraints..."
                value={newCampaignGuidance}
                onChange={(e) => setNewCampaignGuidance(e.target.value)}
                rows={2}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setIsNewCampaignOpen(false)} disabled={isCreating}>
              Cancel
            </Button>
            <Button onClick={handleAddCampaign} disabled={isCreating}>
              {isCreating ? 'Creating...' : 'Create Campaign'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
