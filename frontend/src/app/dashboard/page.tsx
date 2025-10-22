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
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import Image from 'next/image';
import { ArrowRight, Folder, ImageIcon, Sparkles, Play } from 'lucide-react';
import Link from 'next/link';
import type { Asset, AssetGroup, Campaign } from '@/lib/types';
import { assetsAPI } from '@/lib/api/assets';
import { campaignsAPI } from '@/lib/api/campaigns';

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


export default function DashboardPage() {
  const [recentAssets, setRecentAssets] = useState<Asset[]>([]);
  const [recentCampaigns, setRecentCampaigns] = useState<Campaign[]>([]);
  const [isLoadingAssets, setIsLoadingAssets] = useState(true);
  const [isLoadingCampaigns, setIsLoadingCampaigns] = useState(true);
  const [assetsError, setAssetsError] = useState<string | null>(null);
  const [campaignsError, setCampaignsError] = useState<string | null>(null);

  useEffect(() => {
    const fetchRecentAssets = async () => {
      try {
        setIsLoadingAssets(true);
        setAssetsError(null);
        const data = await assetsAPI.listAssetGroups();
        // Take the first 4 assets (already sorted by newest first from the API)
        const recentAssets = data.slice(0, 4);
        setRecentAssets(recentAssets.map(transformAssetGroupToAsset));
      } catch (err) {
        setAssetsError(err instanceof Error ? err.message : 'An unknown error occurred');
        setRecentAssets([]);
      } finally {
        setIsLoadingAssets(false);
      }
    };

    const fetchRecentCampaigns = async () => {
      try {
        setIsLoadingCampaigns(true);
        setCampaignsError(null);
        const data = await campaignsAPI.listCampaigns();
        // Take the first 4 campaigns (assuming they come sorted by newest first)
        const recent = data.slice(0, 4);
        setRecentCampaigns(recent);
      } catch (err) {
        setCampaignsError(err instanceof Error ? err.message : 'An unknown error occurred');
        setRecentCampaigns([]);
      } finally {
        setIsLoadingCampaigns(false);
      }
    };

    fetchRecentAssets();
    fetchRecentCampaigns();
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
            {isLoadingAssets ? (
              <div className="text-center py-10">
                <p>Loading recent assets...</p>
              </div>
            ) : assetsError ? (
              <div className="text-center py-10 text-red-500">
                <p>Error: {assetsError}</p>
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-4">
                  {recentAssets.map(asset => {
                    const isVideo = asset.gcs_path.endsWith('.mp4') || asset.gcs_path.endsWith('.webm');
                    const thumbnailIsImage = asset.thumbnailUrl && (
                      asset.thumbnailUrl.includes('.jpg') ||
                      asset.thumbnailUrl.includes('.jpeg') ||
                      asset.thumbnailUrl.includes('.png') ||
                      asset.thumbnailUrl.includes('.webp') ||
                      !asset.thumbnailUrl.includes('.mp4')
                    );
                    return (
                      <Link href="/dashboard/assets" key={asset.id} className="group relative block overflow-hidden rounded-md">
                          <div className="relative w-full aspect-video bg-muted">
                            {asset.thumbnailUrl ? (
                              isVideo && !thumbnailIsImage ? (
                                // For videos where thumbnail is also a video file, use video element
                                <>
                                  <video
                                    src={asset.thumbnailUrl}
                                    className="w-full h-full object-cover transition-transform group-hover:scale-105"
                                    muted
                                    playsInline
                                    onLoadedData={(e) => {
                                      // Capture first frame
                                      const video = e.target as HTMLVideoElement;
                                      video.currentTime = 0;
                                    }}
                                  />
                                  <div className="absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2 pointer-events-none">
                                    <div className="bg-white/90 backdrop-blur-sm rounded-full p-2 shadow-lg group-hover:scale-110 transition-transform">
                                      <Play className="h-5 w-5 text-gray-900 fill-gray-900 ml-0.5" />
                                    </div>
                                  </div>
                                </>
                              ) : (
                                // For images or video thumbnails that are images
                                <>
                                  <Image 
                                    src={asset.thumbnailUrl} 
                                    alt={asset.name} 
                                    fill
                                    sizes="(max-width: 768px) 100vw, 50vw"
                                    className="object-cover transition-transform group-hover:scale-105" 
                                  />
                                  {isVideo && (
                                    <div className="absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2 pointer-events-none">
                                      <div className="bg-white/90 backdrop-blur-sm rounded-full p-2 shadow-lg group-hover:scale-110 transition-transform">
                                        <Play className="h-5 w-5 text-gray-900 fill-gray-900 ml-0.5" />
                                      </div>
                                    </div>
                                  )}
                                </>
                              )
                            ) : (
                              <div className="flex items-center justify-center h-full bg-gray-200">
                                <ImageIcon className="h-8 w-8 text-gray-400" />
                              </div>
                            )}
                          </div>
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
            {isLoadingCampaigns ? (
              <div className="text-center py-10">
                <p>Loading campaigns...</p>
              </div>
            ) : campaignsError ? (
              <div className="text-center py-10 text-red-500">
                <p>Error: {campaignsError}</p>
              </div>
            ) : recentCampaigns.length === 0 ? (
              <div className="text-center py-10 text-muted-foreground">
                <p>No campaigns yet</p>
              </div>
            ) : (
              recentCampaigns.map(campaign => (
                <Link href={`/dashboard/campaigns/${campaign.campaign_id}`} key={campaign.campaign_id} className="flex items-center justify-between p-2 rounded-md hover:bg-muted">
                    <div>
                        <p className="font-semibold">{campaign.name}</p>
                        <p className="text-sm text-muted-foreground">{campaign.assets?.length || 0} assets</p>
                    </div>
                    <Badge variant={campaign.campaign_status === 'APPROVED' ? 'default' : 'secondary'}>
                      {campaign.campaign_status.replace('_', ' ').toLowerCase()}
                    </Badge>
                </Link>
              ))
            )}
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
