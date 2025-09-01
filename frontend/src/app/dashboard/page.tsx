'use client';

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import Image from 'next/image';
import { ArrowRight, Folder, ImageIcon, Sparkles } from 'lucide-react';
import Link from 'next/link';
import type { Asset } from '@/lib/types';


const placeholderAssets: Asset[] = [
  { id: '1', type: 'image', name: 'Summer Campaign Image 1', url: 'https://picsum.photos/seed/1/600/400', thumbnailUrl: 'https://picsum.photos/seed/1/300/200', tags: ['summer', 'beach'], campaign: 'Summer 2024' },
  { id: '2', type: 'image', name: 'Product Shot - Blue Bottle', url: 'https://picsum.photos/seed/2/600/400', thumbnailUrl: 'https://picsum.photos/seed/2/300/200', tags: ['product', 'blue'], campaign: 'Q3 Products', alignmentScore: { score: 0.85, justification: "The use of the primary blue color is excellent. However, the logo placement is slightly off-center.", guidelineId: '1' } },
  { id: '3', type: 'image', name: 'Winter Ad', url: 'https://picsum.photos/seed/3/600/400', thumbnailUrl: 'https://picsum.photos/seed/3/300/200', tags: ['winter', 'ad'], campaign: 'Winter 2024' },
  { id: '4', type: 'image', name: 'Team Photo', url: 'https://picsum.photos/seed/4/600/400', thumbnailUrl: 'https://picsum.photos/seed/4/300/200', tags: ['team', 'corporate'], campaign: 'Internal' },
];

const placeholderCampaigns = [
    { id: '1', name: 'Summer 2024', assetCount: 2, status: 'In Progress' },
    { id: '2', name: 'Q3 Products', assetCount: 1, status: 'Planning' },
    { id: '3', name: 'Winter 2024', assetCount: 1, status: 'Completed' },
];

export default function DashboardPage() {

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-bold font-headline tracking-tight">Dashboard</h1>
        <p className="text-muted-foreground">An overview of your brand assets and campaigns.</p>
      </div>

      <div className="grid gap-8 md:grid-cols-2">
        {/* Recent Assets */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="flex items-center gap-2"><ImageIcon className="h-5 w-5" /> Recent Assets</CardTitle>
            <Button asChild variant="ghost" size="sm">
                <Link href="/dashboard/assets">View all <ArrowRight className="ml-2 h-4 w-4" /></Link>
            </Button>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 gap-4">
                {placeholderAssets.slice(0, 4).map(asset => (
                    <Link href="/dashboard/assets" key={asset.id} className="group relative">
                        <Image src={asset.thumbnailUrl} alt={asset.name} width={300} height={200} className="rounded-md object-cover aspect-video transition-transform group-hover:scale-105" data-ai-hint="stock image" />
                        <div className="absolute bottom-0 left-0 right-0 bg-black/50 p-2 text-white rounded-b-md">
                            <p className="text-xs font-semibold truncate">{asset.name}</p>
                        </div>
                    </Link>
                ))}
            </div>
          </CardContent>
        </Card>

        {/* Active Campaigns */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="flex items-center gap-2"><Folder className="h-5 w-5" /> Active Campaigns</CardTitle>
             <Button asChild variant="ghost" size="sm">
                <Link href="/dashboard/campaigns">View all <ArrowRight className="ml-2 h-4 w-4" /></Link>
            </Button>
          </CardHeader>
          <CardContent className="space-y-4">
            {placeholderCampaigns.map(campaign => (
                <Link href={`/dashboard/campaigns/${campaign.id}`} key={campaign.id} className="flex items-center justify-between p-2 rounded-md hover:bg-muted">
                    <div>
                        <p className="font-semibold">{campaign.name}</p>
                        <p className="text-sm text-muted-foreground">{campaign.assetCount} assets</p>
                    </div>
                    <Badge variant={campaign.status === 'Completed' ? 'default' : 'secondary'}>{campaign.status}</Badge>
                </Link>
            ))}
          </CardContent>
        </Card>
      </div>
       <Card className="bg-gradient-to-r from-primary/10 to-accent/10">
            <CardContent className="p-6 flex flex-col md:flex-row items-center justify-between gap-4">
                <div className="flex items-center gap-4">
                    <Sparkles className="h-10 w-10 text-primary" />
                    <div>
                        <h3 className="text-xl font-bold font-headline">Generate with AI</h3>
                        <p className="text-muted-foreground">Create on-brand images in seconds.</p>
                    </div>
                </div>
                <Button asChild size="lg">
                    <Link href="/dashboard/generate">Start Generating</Link>
                </Button>
            </CardContent>
       </Card>

    </div>
  );
}
