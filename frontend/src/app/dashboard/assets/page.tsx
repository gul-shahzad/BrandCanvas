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

import {AssetModal} from '@/components/AssetModal';
import {Badge} from '@/components/ui/badge';
import {Button} from '@/components/ui/button';
import {Card, CardContent} from '@/components/ui/card';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import {Input} from '@/components/ui/input';
import {Label} from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import {assetsAPI} from '@/lib/api/assets';
import {guidelinesAPI} from '@/lib/api/guidelines';
import type {Asset, AssetEvaluation, AssetGroup, Guideline} from '@/lib/types';
import {Folder, Play, Plus, PlusCircle, UploadCloud, X} from 'lucide-react';
import Image from 'next/image';
import {useRouter} from 'next/navigation';
import {useEffect, useRef, useState} from 'react';

import {AddToCampaignModal} from '@/components/AddToCampaignModal';
import {useToast} from '@/hooks/use-toast';
import { uploadsAPI } from '@/lib/api/uploads';
import { Progress } from '@/components/ui/progress';

// Helper function to transform backend data into frontend format
const transformAssetGroupToAsset = (group: AssetGroup): Asset => {
  const evaluation = group.evaluation_score as AssetEvaluation | undefined;

  return {
    id: group.id,
    versionId: group.active_version.id,
    name: group.name,
    url: group.active_version.url,
    thumbnailUrl: group.active_version.thumbnail_url,
    category: group.category.toLowerCase(),
    gcs_path: group.active_version.gcs_path,
    tags: group.tags || [group.category], // Use actual tags if available
    campaign: group.category,
    alignmentScore: evaluation
      ? {
          score: evaluation.final_score,
          justification: `Overall score: ${(evaluation.final_score * 100).toFixed(1)}%`,
          guidelineId: evaluation.guideline_verdicts?.[0]?.guideline_id ?? '',
        }
      : undefined,
    evaluation,
  } as Asset;
};

export default function AssetsPage() {
  const [assetGroups, setAssetGroups] = useState<AssetGroup[]>([]);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedAssetGroup, setSelectedAssetGroup] = useState<AssetGroup | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [filterCategory, setFilterCategory] = useState('all');
  const [isUploadModalOpen, setIsUploadModalOpen] = useState(false);
  const [guidelines, setGuidelines] = useState<Guideline[]>([]);
  const [addToCampaignModalOpen, setAddToCampaignModalOpen] = useState(false);
  const [selectedAssetForCampaign, setSelectedAssetForCampaign] = useState<AssetGroup | null>(null);
  const { toast } = useToast();
  const router = useRouter();

  const fetchAssets = async () => {
    try {
      setIsLoading(true);
      setError(null);
      const data: AssetGroup[] = await assetsAPI.listAssetGroups();
      setAssetGroups(data);
      setAssets(data.map(transformAssetGroupToAsset));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An unknown error occurred');
      setAssetGroups([]);
      setAssets([]);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchAssets();
    fetchGuidelines();
  }, []);

  const fetchGuidelines = async () => {
    try {
      const data = await guidelinesAPI.listGuidelines();
      setGuidelines(data);
    } catch (err) {
      console.error('Error fetching guidelines:', err);
    }
  };

  const handleSelectAsset = (asset: Asset) => {
    // Find the corresponding AssetGroup
    const assetGroup = assetGroups.find(ag => ag.id === asset.id);
    if (assetGroup) {
      setSelectedAssetGroup(assetGroup);
    }
  };

  const handleAssetUpdate = (updatedAssetGroup: AssetGroup) => {
    // Update both assetGroups and assets arrays
    setAssetGroups(assetGroups.map(ag => ag.id === updatedAssetGroup.id ? updatedAssetGroup : ag));
    const updatedAsset = transformAssetGroupToAsset(updatedAssetGroup);
    setAssets(assets.map(a => a.id === updatedAsset.id ? updatedAsset : a));
  };

  const handleAssetDelete = (assetId: string) => {
    // Remove from both arrays
    setAssetGroups(assetGroups.filter(ag => ag.id !== assetId));
    setAssets(assets.filter(a => a.id !== assetId));
    setSelectedAssetGroup(null);
  };

  const handleRefineImage = () => {
    if (!selectedAssetGroup) return;

    // Store asset data in sessionStorage for the generate page to retrieve
    const selectedAsset = transformAssetGroupToAsset(selectedAssetGroup);
    sessionStorage.setItem('refineAsset', JSON.stringify({
      url: selectedAsset.url,
      name: selectedAsset.name,
      mode: 'refine'
    }));

    // Close the modal before navigating
    setSelectedAssetGroup(null);

    router.push('/dashboard/generate');
  };

  const handleCreateVideoWithAsset = (frameType: 'start' | 'end') => {
    if (!selectedAssetGroup) return;

    // Store asset data in sessionStorage for the generate page to retrieve
    const selectedAsset = transformAssetGroupToAsset(selectedAssetGroup);
    sessionStorage.setItem('videoFrameAsset', JSON.stringify({
      url: selectedAsset.url,
      name: selectedAsset.name,
      frameType: frameType
    }));

    // Close the modal before navigating
    setSelectedAssetGroup(null);

    router.push('/dashboard/generate?tab=video');
  };

  const allCategories = ['all', ...Array.from(new Set(assets.map(a => a.category)))];

  const filteredAssets = assets.filter(asset => {
    // Category filter
    const categoryMatch = filterCategory !== 'all' ? asset.category === filterCategory : true;

    // Search query filter (searches name, category, and tags)
    let searchMatch = true;
    if (searchQuery) {
      const query = searchQuery.toLowerCase();
      searchMatch =
        // Search in name
        asset.name.toLowerCase().includes(query) ||
        // Search in category
        asset.category.toLowerCase().includes(query) ||
        // Search in tags
        asset.tags.some(tag => tag.toLowerCase().includes(query));
    }

    return categoryMatch && searchMatch;
  });


  return (
    <>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold font-headline tracking-tight">Assets</h1>
            <p className="text-muted-foreground">Browse, filter, and manage your brand assets.</p>
          </div>
          <Button size="lg" onClick={() => setIsUploadModalOpen(true)}>
            <PlusCircle className="mr-2 h-5 w-5" />
            Upload Asset
          </Button>
        </div>

        <Card>
          <CardContent className="p-4">
            <div className="flex flex-col md:flex-row items-center gap-4">
              <div className="flex-1 w-full md:w-auto">
                <Input
                  placeholder="Search by name, category, or tags..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
              </div>
              <div className="w-full md:w-[200px]">
                <Select value={filterCategory} onValueChange={setFilterCategory}>
                  <SelectTrigger>
                    <SelectValue placeholder="Filter by category..." />
                  </SelectTrigger>
                  <SelectContent>
                    {allCategories.map(category => (
                      <SelectItem key={category} value={category}>
                        {category === 'all' ? 'All Categories' : category}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>
            {(searchQuery || filterCategory !== 'all') && (
              <div className="mt-3 text-sm text-muted-foreground">
                Showing {filteredAssets.length} of {assets.length} assets
                {searchQuery && ` matching "${searchQuery}"`}
                {filterCategory !== 'all' && ` in ${filterCategory}`}
              </div>
            )}
          </CardContent>
        </Card>

        {isLoading ? (
          <div className="text-center py-10">
            <p>Loading assets...</p>
          </div>
        ) : error ? (
          <div className="text-center py-10 text-red-500">
            <p>Error: {error}</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-4">
            {filteredAssets.map(asset => {
              const isVideo = asset.gcs_path.endsWith('.mp4') || asset.gcs_path.endsWith('.webm');
              const thumbnailIsImage = asset.thumbnailUrl && (
                asset.thumbnailUrl.includes('.jpg') ||
                asset.thumbnailUrl.includes('.jpeg') ||
                asset.thumbnailUrl.includes('.png') ||
                asset.thumbnailUrl.includes('.webp') ||
                !asset.thumbnailUrl.includes('.mp4')
              );
              return (
              <Card key={asset.id} className="overflow-hidden cursor-pointer hover:shadow-lg transition-shadow group relative" onClick={() => handleSelectAsset(asset)}>
                <div className="relative aspect-video bg-muted">
                  {asset.thumbnailUrl ? (
                    isVideo && !thumbnailIsImage ? (
                      // For videos where thumbnail is also a video file, use video element
                      <>
                        <video
                          src={asset.thumbnailUrl}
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
                          src={asset.thumbnailUrl}
                          alt={asset.name}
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
                      <Folder className="h-8 w-8 text-gray-400" />
                    </div>
                  )}
                  {asset.alignmentScore && (
                    <div className="absolute top-2 right-2 z-10">
                      <Badge variant={asset.alignmentScore.score > 0.8 ? 'default' : 'destructive'} className={`${asset.alignmentScore.score > 0.8 ? 'bg-green-500' : 'bg-red-500'} text-white`}>
                        {Math.round(asset.alignmentScore.score * 100)}%
                      </Badge>
                    </div>
                  )}
                </div>
                <button
                  className="absolute bottom-2 right-2 bg-primary text-primary-foreground rounded-full p-1.5 opacity-0 group-hover:opacity-100 transition-opacity hover:bg-primary/90 z-20"
                  onClick={(e) => {
                    e.stopPropagation();
                    const assetGroup = assetGroups.find(ag => ag.id === asset.id);
                    if (assetGroup) {
                      setSelectedAssetForCampaign(assetGroup);
                      setAddToCampaignModalOpen(true);
                    }
                  }}
                  title="Add to Campaign"
                >
                  <Plus className="h-4 w-4" />
                </button>
                <div className="p-3">
                  <h3 className="font-semibold truncate" title={asset.name}>{asset.name}</h3>
                  <p className="text-xs text-muted-foreground mt-1 capitalize">{asset.category}</p>
                  {asset.tags && asset.tags.length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-2">
                      {asset.tags.slice(0, 3).map((tag, index) => (
                        <Badge
                          key={`${tag}-${index}`}
                          variant="secondary"
                          className="text-xs px-1.5 py-0"
                          title={tag}
                        >
                          {tag.length > 15 ? tag.substring(0, 15) + '...' : tag}
                        </Badge>
                      ))}
                      {asset.tags.length > 3 && (
                        <Badge variant="outline" className="text-xs px-1.5 py-0">
                          +{asset.tags.length - 3}
                        </Badge>
                      )}
                    </div>
                  )}
                </div>
              </Card>
            )})}
          </div>
        )}

        <UploadAssetModal
          isOpen={isUploadModalOpen}
          onClose={() => setIsUploadModalOpen(false)}
          onUploadSuccess={() => {
            setIsUploadModalOpen(false);
            fetchAssets();
            toast({
              title: "Upload Successful",
              description: "Your new asset has been added.",
            });
          }}
        />

        <AssetModal
          asset={selectedAssetGroup}
          guidelines={guidelines}
          onClose={() => setSelectedAssetGroup(null)}
          onAssetUpdate={handleAssetUpdate}
          onAssetDelete={handleAssetDelete}
          isEditMode={true}
          onRefineImage={handleRefineImage}
          onCreateVideoWithAsset={handleCreateVideoWithAsset}
        />

        <AddToCampaignModal
          isOpen={addToCampaignModalOpen}
          onClose={() => {
            setAddToCampaignModalOpen(false);
            setSelectedAssetForCampaign(null);
          }}
          asset={selectedAssetForCampaign}
        />

        <AddToCampaignModal
          isOpen={addToCampaignModalOpen}
          onClose={() => {
            setAddToCampaignModalOpen(false);
            setSelectedAssetForCampaign(null);
          }}
          asset={selectedAssetForCampaign}
        />
      </div>
    </>
  );
}

// --- Upload Asset Modal Component ---
interface UploadAssetModalProps {
  isOpen: boolean;
  onClose: () => void;
  onUploadSuccess: () => void;
}

function UploadAssetModal({ isOpen, onClose, onUploadSuccess }: UploadAssetModalProps) {
  const [name, setName] = useState('');
  const [category, setCategory] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!file) {
      setPreview(null);
      return;
    }
    const objectUrl = URL.createObjectURL(file);
    setPreview(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [file]);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
    }
  };

  const handleDragOver = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      setFile(e.dataTransfer.files[0]);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !name || !category) {
      setError('Please fill in all fields and select a file.');
      return;
    }

    setIsUploading(true);
    setError(null);
    setUploadProgress(0);

    try {
      // 1. Get signed URL from your backend
      const { signed_url, gcs_url } = await uploadsAPI.getSignedUrl(file, file.name);

      // 2. Upload file directly to GCS
      await uploadsAPI.uploadFileToGCS(signed_url, file, (progress) => {
        setUploadProgress(progress);
      });

      // 3. Notify your backend that the upload is complete
      await assetsAPI.createAssetFromGCS({
        name,
        category,
        gcs_path: gcs_url,
        prompt: `Uploaded by user: ${file.name}`,
      });

      onUploadSuccess();
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'An unknown error occurred';
      setError(errorMessage);
    } finally {
      setIsUploading(false);
    }
  };

  const handleClose = () => {
    setName('');
    setCategory('');
    setFile(null);
    setError(null);
    setIsUploading(false);
    setUploadProgress(0);
    onClose();
  }

  return (
    <Dialog open={isOpen} onOpenChange={handleClose}>
      <DialogContent onInteractOutside={(e) => e.preventDefault()} >
        <DialogHeader>
          <DialogTitle>Upload New Asset</DialogTitle>
          <DialogDescription>
            Add a new asset by providing a name, category, and media file.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="name">Asset Name</Label>
            <Input id="name" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g., 'Summer Campaign Logo'" required />
          </div>
          <div className="space-y-2">
            <Label htmlFor="category">Category</Label>
            <Input id="category" value={category} onChange={(e) => setCategory(e.target.value)} placeholder="e.g., 'IMAGE', 'VIDEO', 'DOCUMENT'" required />
          </div>
          <div className="space-y-2">
            <Label>Asset File</Label>
            <div
              className="relative border-2 border-dashed border-muted-foreground/30 rounded-lg p-6 text-center cursor-pointer hover:border-primary"
              onClick={() => fileInputRef.current?.click()}
              onDragOver={handleDragOver}
              onDrop={handleDrop}
            >
              <input
                type="file"
                ref={fileInputRef}
                onChange={handleFileChange}
                className="hidden"
                accept="image/*,video/*"
              />
              {preview ? (
                <>
                  {file?.type.startsWith('video/') ? (
                    <video src={preview} width={400} className="mx-auto rounded-md object-contain" controls />
                  ) : (
                    <Image src={preview} alt="File preview" width={150} height={150} className="mx-auto rounded-md object-contain" />
                  )}
                   <Button variant="ghost" size="icon" className="absolute top-2 right-2" onClick={(e) => { e.stopPropagation(); setFile(null); }}>
                    <X className="h-4 w-4" />
                  </Button>
                </>
              ) : (
                <div className="flex flex-col items-center gap-2 text-muted-foreground">
                  <UploadCloud className="h-10 w-10" />
                  <span>Drag & drop a file or click to select</span>
                  <span className="text-xs">Images or videos</span>
                </div>
              )}
            </div>
          </div>

          {isUploading && (
            <div className="space-y-2">
              <Label>Upload Progress</Label>
              <Progress value={uploadProgress} />
              <p className="text-sm text-muted-foreground text-center">{uploadProgress}%</p>
            </div>
          )}

          {error && <p className="text-sm text-red-500">{error}</p>}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={handleClose} disabled={isUploading}>
              Cancel
            </Button>
            <Button type="submit" disabled={isUploading || !file}>
              {isUploading ? 'Uploading...' : 'Upload'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
