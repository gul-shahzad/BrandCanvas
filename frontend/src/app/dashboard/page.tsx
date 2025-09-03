'use client';

import { useState, useEffect } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import Image from 'next/image';
import { ArrowRight, Folder, ImageIcon, Sparkles } from 'lucide-react';
import Link from 'next/link';
import type { Asset, AssetGroup } from '@/lib/types';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

const transformAssetGroupToAsset = (group: AssetGroup): Asset => {
  return {
    id: group.id,
    versionId: group.active_version.id,
    name: group.name,
    category: group.category,
    url: group.active_version.url,
    thumbnailUrl: group.active_version.thumbnail_url,
    gcs_path: group.active_version.gcs_path,
    tags: [group.category],
    campaign: group.category,
    alignmentScore: undefined,
  };
};

const placeholderCampaigns = [
    { id: '1', name: 'Summer 2024', assetCount: 2, status: 'In Progress' },
    { id: '2', name: 'Q3 Products', assetCount: 1, status: 'Planning' },
    { id: '3', name: 'Winter 2024', assetCount: 1, status: 'Completed' },
];

export default function DashboardPage() {
  const [recentAssets, setRecentAssets] = useState<Asset[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchRecentAssets = async () => {
      try {
        setIsLoading(true);
        setError(null);
        const response = await fetch(`${API_URL}/api/v1/assets/groups`);
        if (!response.ok) {
          throw new Error('Failed to fetch recent assets');
        }
        const data: AssetGroup[] = await response.json();
        // Sort by name descending as a proxy for recency and take the first 4
        const sortedAssets = data
          .sort((a, b) => b.name.localeCompare(a.name))
          .slice(0, 4);
        setRecentAssets(sortedAssets.map(transformAssetGroupToAsset));
      } catch (err) {
        setError(err instanceof Error ? err.message : 'An unknown error occurred');
        setRecentAssets([]);
      } finally {
        setIsLoading(false);
      }
    };

    fetchRecentAssets();
  }, []);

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
            {isLoading ? (
              <div className="text-center py-10">
                <p>Loading recent assets...</p>
              </div>
            ) : error ? (
              <div className="text-center py-10 text-red-500">
                <p>Error: {error}</p>
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-4">
                  {recentAssets.map(asset => {
                    const isVideo = asset.gcs_path.endsWith('.mp4') || asset.gcs_path.endsWith('.webm');
                    return (
                      <Link href="/dashboard/assets" key={asset.id} className="group relative block overflow-hidden rounded-md">
                          {isVideo ? (
                            <video
                              src={asset.thumbnailUrl}
                              muted
                              loop
                              playsInline
                              className="w-full h-full object-cover transition-transform group-hover:scale-105"
                            />
                          ) : (
                            <Image src={asset.thumbnailUrl} alt={asset.name} width={300} height={200} className="w-full object-cover aspect-video transition-transform group-hover:scale-105" />
                          )}
                          <div className="absolute bottom-0 left-0 right-0 bg-black/50 p-2 text-white">
                              <p className="text-xs font-semibold truncate">{asset.campaign} - {asset.name}</p>
                          </div>
                      </Link>
                  )})}
              </div>
            )}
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
