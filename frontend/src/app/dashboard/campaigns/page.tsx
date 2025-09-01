'use client';

import { useState } from 'react';
import Link from 'next/link';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { PlusCircle, Folder, Users, Calendar } from 'lucide-react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';

type Campaign = {
  id: string;
  name: string;
  description: string;
  assetCount: number;
  owner: string;
  dueDate: string;
};

const placeholderCampaigns: Campaign[] = [
  { id: '1', name: 'Summer 2024', description: 'All assets for the summer marketing push.', assetCount: 2, owner: 'Marketing Team', dueDate: '2024-08-31' },
  { id: '2', name: 'Q3 Products', description: 'New product launch materials.', assetCount: 1, owner: 'Product Team', dueDate: '2024-09-30' },
  { id: '3', name: 'Winter 2024', description: 'Holiday season campaigns.', assetCount: 1, owner: 'Marketing Team', dueDate: '2024-11-15' },
  { id: '4', name: 'Brand Kit', description: 'Core brand assets and logos.', assetCount: 1, owner: 'Design Team', dueDate: '2025-01-01' },
  { id: '5', name: 'Internal', description: 'Assets for internal use only.', assetCount: 1, owner: 'HR', dueDate: 'N/A' },
];

export default function CampaignsPage() {
  const [campaigns, setCampaigns] = useState<Campaign[]>(placeholderCampaigns);
  const [isNewCampaignOpen, setIsNewCampaignOpen] = useState(false);
  const [newCampaignName, setNewCampaignName] = useState('');
  const [newCampaignDescription, setNewCampaignDescription] = useState('');

  const handleAddCampaign = () => {
    if (!newCampaignName) return;
    const newCampaign: Campaign = {
      id: String(Date.now()),
      name: newCampaignName,
      description: newCampaignDescription,
      assetCount: 0,
      owner: 'You',
      dueDate: 'N/A',
    };
    setCampaigns(prev => [newCampaign, ...prev]);
    setIsNewCampaignOpen(false);
    setNewCampaignName('');
    setNewCampaignDescription('');
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold font-headline tracking-tight">Campaigns</h1>
          <p className="text-muted-foreground">Organize your assets into campaigns.</p>
        </div>
        <Button size="lg" onClick={() => setIsNewCampaignOpen(true)}>
          <PlusCircle className="mr-2 h-5 w-5" />
          New Campaign
        </Button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
        {campaigns.map(campaign => (
          <Link key={campaign.id} href={`/dashboard/campaigns/${campaign.id}`} className="block">
            <Card className="flex flex-col h-full hover:shadow-lg transition-shadow">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Folder className="h-5 w-5 text-primary" />
                  <span>{campaign.name}</span>
                </CardTitle>
              </CardHeader>
              <CardContent className="flex-1 space-y-4">
                <p className="text-sm text-muted-foreground min-h-[40px]">{campaign.description}</p>
                <div className="text-sm space-y-2">
                  <div className="flex items-center">
                    <strong className="w-24">Assets:</strong>
                    <span>{campaign.assetCount}</span>
                  </div>
                  <div className="flex items-center">
                     <Users className="mr-2 h-4 w-4 text-muted-foreground" />
                    <strong className="w-20">Owner:</strong>
                    <span>{campaign.owner}</span>
                  </div>
                  <div className="flex items-center">
                    <Calendar className="mr-2 h-4 w-4 text-muted-foreground" />
                    <strong className="w-20">Due Date:</strong>
                    <span>{campaign.dueDate}</span>
                  </div>
                </div>
              </CardContent>
            </Card>
          </Link>
        ))}
      </div>

      <Dialog open={isNewCampaignOpen} onOpenChange={setIsNewCampaignOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Create New Campaign</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <Input
              placeholder="Campaign Name"
              value={newCampaignName}
              onChange={(e) => setNewCampaignName(e.target.value)}
            />
            <Input
              placeholder="Campaign Description (optional)"
              value={newCampaignDescription}
              onChange={(e) => setNewCampaignDescription(e.target.value)}
            />
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setIsNewCampaignOpen(false)}>Cancel</Button>
            <Button onClick={handleAddCampaign}>Create</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
