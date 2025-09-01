'use client';

import { useState, useEffect } from 'react';
import { useParams } from 'next/navigation';
import type { Asset } from '@/lib/types';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import Image from 'next/image';
import { ArrowLeft, Calendar, Users, Folder, PlusCircle } from 'lucide-react';
import Link from 'next/link';

// NOTE: Using placeholder data. In a real app, this would be fetched from a server.
const placeholderAssets: Asset[] = [
  { id: '1', type: 'image', name: 'Summer Campaign Image 1', url: 'https://picsum.photos/seed/1/600/400', thumbnailUrl: 'https://picsum.photos/seed/1/300/200', tags: ['summer', 'beach'], campaign: 'Summer 2024' },
  { id: '2', type: 'image', name: 'Social Media Post', url: 'https://picsum.photos/seed/5/600/400', thumbnailUrl: 'https://picsum.photos/seed/5/300/200', tags: ['social', 'instagram'], campaign: 'Summer 2024' },
  { id: '2', type: 'image', name: 'Product Shot - Blue Bottle', url: 'https://picsum.photos/seed/2/600/400', thumbnailUrl: 'https://picsum.photos/seed/2/300/200', tags: ['product', 'blue'], campaign: 'Q3 Products', alignmentScore: { score: 0.85, justification: "The use of the primary blue color is excellent. However, the logo placement is slightly off-center.", guidelineId: '1' } },
  { id: '3', type: 'image', name: 'Winter Ad', url: 'https://picsum.photos/seed/3/600/400', thumbnailUrl: 'https://picsum.photos/seed/3/300/200', tags: ['winter', 'ad'], campaign: 'Winter 2024' },
  { id: '6', type: 'image', name: 'Logo Variation - Dark', url: 'https://picsum.photos/seed/6/600/400', thumbnailUrl: 'https://picsum.photos/seed/6/300/200', tags: ['logo', 'branding'], campaign: 'Brand Kit', alignmentScore: { score: 0.98, justification: "Perfectly adheres to the color and spacing guidelines for dark backgrounds.", guidelineId: '1' } },
  { id: '4', type: 'image', name: 'Team Photo', url: 'https://picsum.photos/seed/4/600/400', thumbnailUrl: 'https://picsum.photos/seed/4/300/200', tags: ['team', 'corporate'], campaign: 'Internal' },
];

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

export default function CampaignDetailPage() {
  const params = useParams();
  const campaignId = params.id as string;

  const [campaign, setCampaign] = useState<Campaign | null>(null);
  const [campaignAssets, setCampaignAssets] = useState<Asset[]>([]);

  useEffect(() => {
    if (campaignId) {
      const foundCampaign = placeholderCampaigns.find(c => c.id === campaignId);
      if(foundCampaign) {
        setCampaign(foundCampaign);
        const assets = placeholderAssets.filter(a => a.campaign === foundCampaign.name);
        setCampaignAssets(assets);
      }
    }
  }, [campaignId]);

  if (!campaign) {
    return <div>Loading campaign...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Button variant="outline" size="icon" asChild>
            <Link href="/dashboard/campaigns"><ArrowLeft /></Link>
        </Button>
        <div>
            <h1 className="text-3xl font-bold font-headline tracking-tight">{campaign.name}</h1>
            <p className="text-muted-foreground">{campaign.description}</p>
        </div>
      </div>

      <Card>
        <CardContent className="p-6 grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
             <div className="flex items-center">
                <Folder className="mr-3 h-5 w-5 text-muted-foreground" />
                <div>
                    <strong className="block">Campaign</strong>
                    <span>{campaign.name}</span>
                </div>
            </div>
            <div className="flex items-center">
                <Users className="mr-3 h-5 w-5 text-muted-foreground" />
                <div>
                    <strong className="block">Owner</strong>
                    <span>{campaign.owner}</span>
                </div>
            </div>
            <div className="flex items-center">
                <Calendar className="mr-3 h-5 w-5 text-muted-foreground" />
                <div>
                    <strong className="block">Due Date</strong>
                    <span>{campaign.dueDate}</span>
                </div>
            </div>
        </CardContent>
      </Card>
      
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold font-headline">Assets ({campaignAssets.length})</h2>
        <Button>
          <PlusCircle className="mr-2 h-5 w-5" />
          Add Asset
        </Button>
      </div>


      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-4">
        {campaignAssets.map(asset => (
          <Card key={asset.id} className="overflow-hidden cursor-pointer hover:shadow-lg transition-shadow group">
            <div className="relative aspect-video">
              <Image src={asset.thumbnailUrl} alt={asset.name} fill className="object-cover transition-transform group-hover:scale-105" data-ai-hint="stock image" />
              {asset.alignmentScore && (
                <div className="absolute top-2 right-2">
                  <Badge variant={asset.alignmentScore.score > 0.8 ? 'default' : 'destructive'} className={`${asset.alignmentScore.score > 0.8 ? 'bg-green-500' : 'bg-red-500'} text-white`}>
                    {Math.round(asset.alignmentScore.score * 100)}%
                  </Badge>
                </div>
              )}
            </div>
            <div className="p-3">
              <h3 className="font-semibold truncate">{asset.name}</h3>
              <div className="flex flex-wrap gap-1 mt-2">
                {asset.tags.map(tag => (
                  <Badge key={tag} variant="secondary">{tag}</Badge>
                ))}
              </div>
            </div>
          </Card>
        ))}
         {campaignAssets.length === 0 && (
            <div className="col-span-full text-center text-muted-foreground py-10">
                <p>No assets found for this campaign.</p>
            </div>
        )}
      </div>
    </div>
  );
}
