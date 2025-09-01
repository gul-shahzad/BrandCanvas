'use client';

import { useState } from 'react';
import type { Asset } from '@/lib/types';
import { Card, CardContent } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import Image from 'next/image';
import { PlusCircle, SlidersHorizontal, Tag, Folder, Sparkles } from 'lucide-react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '@/components/ui/dialog';
import { Separator } from '@/components/ui/separator';
import { Progress } from '@/components/ui/progress';

const placeholderAssets: Asset[] = [
  { id: '1', type: 'image', name: 'Summer Campaign Image 1', url: 'https://picsum.photos/seed/1/600/400', thumbnailUrl: 'https://picsum.photos/seed/1/300/200', tags: ['summer', 'beach'], campaign: 'Summer 2024' },
  { id: '2', type: 'image', name: 'Product Shot - Blue Bottle', url: 'https://picsum.photos/seed/2/600/400', thumbnailUrl: 'https://picsum.photos/seed/2/300/200', tags: ['product', 'blue'], campaign: 'Q3 Products', alignmentScore: { score: 0.85, justification: "The use of the primary blue color is excellent. However, the logo placement is slightly off-center.", guidelineId: '1' } },
  { id: '3', type: 'image', name: 'Winter Ad', url: 'https://picsum.photos/seed/3/600/400', thumbnailUrl: 'https://picsum.photos/seed/3/300/200', tags: ['winter', 'ad'], campaign: 'Winter 2024' },
  { id: '4', type: 'image', name: 'Team Photo', url: 'https://picsum.photos/seed/4/600/400', thumbnailUrl: 'https://picsum.photos/seed/4/300/200', tags: ['team', 'corporate'], campaign: 'Internal' },
  { id: '5', type: 'image', name: 'Social Media Post', url: 'https://picsum.photos/seed/5/600/400', thumbnailUrl: 'https://picsum.photos/seed/5/300/200', tags: ['social', 'instagram'], campaign: 'Summer 2024' },
  { id: '6', type: 'image', name: 'Logo Variation - Dark', url: 'https://picsum.photos/seed/6/600/400', thumbnailUrl: 'https://picsum.photos/seed/6/300/200', tags: ['logo', 'branding'], campaign: 'Brand Kit', alignmentScore: { score: 0.98, justification: "Perfectly adheres to the color and spacing guidelines for dark backgrounds.", guidelineId: '1' } },
];

export default function AssetsPage() {
  const [assets, setAssets] = useState<Asset[]>(placeholderAssets);
  const [selectedAsset, setSelectedAsset] = useState<Asset | null>(null);
  const [filterTag, setFilterTag] = useState('');
  const [filterCampaign, setFilterCampaign] = useState('all');

  const allCampaigns = ['all', ...Array.from(new Set(assets.map(a => a.campaign)))];

  const filteredAssets = assets.filter(asset => {
    const tagMatch = filterTag ? asset.tags.some(tag => tag.toLowerCase().includes(filterTag.toLowerCase())) : true;
    const campaignMatch = filterCampaign !== 'all' ? asset.campaign === filterCampaign : true;
    return tagMatch && campaignMatch;
  });

  const handleScoreAsset = () => {
    if (selectedAsset) {
      const newScore = Math.random();
      setSelectedAsset({
        ...selectedAsset,
        alignmentScore: {
          score: newScore,
          justification: `This is a new justification for the score of ${newScore.toFixed(2)}. The analysis was run again.`,
          guidelineId: '1',
        },
      });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold font-headline tracking-tight">Assets</h1>
          <p className="text-muted-foreground">Browse, filter, and manage your brand assets.</p>
        </div>
        <Button size="lg">
          <PlusCircle className="mr-2 h-5 w-5" />
          Upload Asset
        </Button>
      </div>

      <Card>
        <CardContent className="p-4">
          <div className="flex flex-col md:flex-row items-center gap-4">
            <div className="flex-1 w-full md:w-auto">
              <Input
                placeholder="Filter by tag..."
                value={filterTag}
                onChange={(e) => setFilterTag(e.target.value)}
              />
            </div>
            <div className="w-full md:w-[200px]">
              <Select value={filterCampaign} onValueChange={setFilterCampaign}>
                <SelectTrigger>
                  <SelectValue placeholder="Filter by campaign..." />
                </SelectTrigger>
                <SelectContent>
                  {allCampaigns.map(campaign => (
                    <SelectItem key={campaign} value={campaign}>
                      {campaign === 'all' ? 'All Campaigns' : campaign}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <Button variant="outline" className="w-full md:w-auto">
              <SlidersHorizontal className="mr-2 h-4 w-4" /> More Filters
            </Button>
          </div>
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-4">
        {filteredAssets.map(asset => (
          <Card key={asset.id} className="overflow-hidden cursor-pointer hover:shadow-lg transition-shadow group" onClick={() => setSelectedAsset(asset)}>
            <div className="relative aspect-video">
              <Image src={asset.thumbnailUrl} alt={asset.name} fill className="object-cover transition-transform group-hover:scale-105" />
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
      </div>

      {selectedAsset && (
        <Dialog open={!!selectedAsset} onOpenChange={(open) => !open && setSelectedAsset(null)}>
          <DialogContent className="max-w-4xl h-[90vh] flex flex-col">
            <DialogHeader>
              <DialogTitle className="font-headline text-2xl">{selectedAsset.name}</DialogTitle>
              <DialogDescription>
                Asset Details & Alignment Score
              </DialogDescription>
            </DialogHeader>
            <Separator />
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6 flex-1 overflow-y-auto pr-2">
              <div className="md:col-span-2 relative bg-muted/30 rounded-lg">
                <Image src={selectedAsset.url} alt={selectedAsset.name} fill className="object-contain rounded-md" />
              </div>
              <div className="space-y-6">
                <div>
                  <h4 className="font-semibold mb-2 flex items-center"><Folder className="mr-2 h-4 w-4 text-muted-foreground" /> Campaign</h4>
                  <Input defaultValue={selectedAsset.campaign} />
                </div>
                <div>
                  <h4 className="font-semibold mb-2 flex items-center"><Tag className="mr-2 h-4 w-4 text-muted-foreground" /> Tags</h4>
                  <Input defaultValue={selectedAsset.tags.join(', ')} placeholder="Add tags, comma separated" />
                </div>
                <Separator />
                <div>
                  <h4 className="font-semibold mb-2">Alignment Score</h4>
                  <div className="space-y-4">
                    <Select>
                      <SelectTrigger>
                        <SelectValue placeholder="Select Guideline..." />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="1">Primary Brand Guidelines</SelectItem>
                        <SelectItem value="2">Social Media Kit</SelectItem>
                      </SelectContent>
                    </Select>
                    <Button onClick={handleScoreAsset} className="w-full">
                      <Sparkles className="mr-2 h-4 w-4" /> Run Alignment Check
                    </Button>
                    {selectedAsset.alignmentScore && (
                      <Card>
                        <CardContent className="p-4 space-y-3">
                          <div className="flex items-center justify-between">
                            <span className="font-bold text-lg">Score: {Math.round(selectedAsset.alignmentScore.score * 100)}%</span>
                            <Progress value={selectedAsset.alignmentScore.score * 100} className="w-2/3" />
                          </div>
                          <p className="text-sm text-muted-foreground">{selectedAsset.alignmentScore.justification}</p>
                        </CardContent>
                      </Card>
                    )}
                  </div>
                </div>
              </div>
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={() => setSelectedAsset(null)}>Close</Button>
              <Button>Save Changes</Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}
