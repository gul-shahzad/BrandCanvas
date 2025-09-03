'use client';

import { useState, useEffect, useRef } from 'react';
import type { Asset, AssetGroup } from '@/lib/types';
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
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import Image from 'next/image';
import { PlusCircle, Trash2, Tag, Folder, Sparkles, UploadCloud, X, Pencil } from 'lucide-react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '@/components/ui/dialog';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog';
import { Separator } from '@/components/ui/separator';
import { Progress } from '@/components/ui/progress';
import { useToast } from '@/hooks/use-toast';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

// Helper function to transform backend data into frontend format
const transformAssetGroupToAsset = (group: AssetGroup): Asset => {
  return {
    id: group.id,
    versionId: group.active_version.id,
    name: group.name,
    url: group.active_version.url,
    thumbnailUrl: group.active_version.thumbnail_url,
    category: group.category.toLowerCase(),
    gcs_path: group.active_version.gcs_path,
    tags: [group.category],
    campaign: group.category,
    alignmentScore: undefined,
  };
};

export default function AssetsPage() {
  const [assets, setAssets] = useState<Asset[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedAsset, setSelectedAsset] = useState<Asset | null>(null);
  const [editingAsset, setEditingAsset] = useState<Partial<Asset> | null>(null);
  const [isDeleteAlertOpen, setIsDeleteAlertOpen] = useState(false);
  const [filterTag, setFilterTag] = useState('');
  const [filterCampaign, setFilterCampaign] = useState('all');
  const [isUploadModalOpen, setIsUploadModalOpen] = useState(false);
  const { toast } = useToast();

  const fetchAssets = async () => {
    try {
      setIsLoading(true);
      setError(null);
      const response = await fetch(`${API_URL}/api/v1/assets/groups`);
      if (!response.ok) {
        throw new Error('Failed to fetch assets');
      }
      const data: AssetGroup[] = await response.json();
      setAssets(data.map(transformAssetGroupToAsset));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An unknown error occurred');
      setAssets([]);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchAssets();
  }, []);

  const handleSelectAsset = (asset: Asset) => {
    setSelectedAsset(asset);
    setEditingAsset({ ...asset });
  };

  const handleSaveChanges = async () => {
    if (!editingAsset || !selectedAsset) return;

    try {
      const response = await fetch(`${API_URL}/api/v1/assets/groups/${selectedAsset.id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: editingAsset.name,
          category: editingAsset.campaign,
        }),
      });

      if (!response.ok) {
        throw new Error('Failed to save changes');
      }

      const updatedGroup: AssetGroup = await response.json();
      const updatedAsset = transformAssetGroupToAsset(updatedGroup);

      setAssets(assets.map(a => (a.id === updatedAsset.id ? updatedAsset : a)));
      setSelectedAsset(null);
      setEditingAsset(null);
      toast({
        title: "Success",
        description: "Asset updated successfully.",
      });
    } catch (err) {
      toast({
        title: "Error",
        description: err instanceof Error ? err.message : 'An unknown error occurred',
        variant: "destructive",
      });
    }
  };

  const handleDeleteAsset = async () => {
    if (!selectedAsset) return;

    try {
      const response = await fetch(`${API_URL}/api/v1/assets/groups/${selectedAsset.id}`, {
        method: 'DELETE',
      });

      if (!response.ok) {
        throw new Error('Failed to delete asset');
      }

      setAssets(assets.filter(a => a.id !== selectedAsset.id));
      setSelectedAsset(null);
      setEditingAsset(null);
      setIsDeleteAlertOpen(false);
      toast({
        title: "Success",
        description: "Asset deleted successfully.",
      });
    } catch (err) {
      toast({
        title: "Error",
        description: err instanceof Error ? err.message : 'An unknown error occurred',
        variant: "destructive",
      });
    }
  };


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
          justification: `This is a new justification for the score of ${newScore.toFixed(2)}.`,
          guidelineId: '1',
        },
      });
    }
  };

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
            </div>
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
              return (
              <Card key={asset.id} className="overflow-hidden cursor-pointer hover:shadow-lg transition-shadow group" onClick={() => handleSelectAsset(asset)}>
                <div className="relative aspect-video bg-muted">
                  {isVideo ? (
                    <video
                      src={asset.thumbnailUrl}
                      muted
                      loop
                      playsInline
                      className="w-full h-full object-cover transition-transform group-hover:scale-105"
                    />
                  ) : (
                    <Image src={asset.thumbnailUrl} alt={asset.name} fill sizes="(max-width: 640px) 100vw, (max-width: 768px) 50vw, (max-width: 1024px) 33vw, (max-width: 1280px) 25vw, 20vw" className="object-cover transition-transform group-hover:scale-105" />
                  )}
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

        {selectedAsset && editingAsset && (
          <Dialog open={!!selectedAsset} onOpenChange={(open) => {
            if (!open) {
              setSelectedAsset(null);
              setEditingAsset(null);
            }
          }}>
            <DialogContent className="max-w-4xl h-[90vh] flex flex-col">
              <DialogHeader>
                <DialogTitle className="font-headline text-2xl flex items-center">
                  <Pencil className="h-6 w-6 mr-3 text-muted-foreground" />
                  Edit Asset
                </DialogTitle>
                <DialogDescription>
                  Modify the details and alignment score for your asset.
                </DialogDescription>
              </DialogHeader>
              <Separator />
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6 flex-1 overflow-y-auto pr-2">
                <div className="md:col-span-2 relative bg-muted/30 rounded-lg">
                  {selectedAsset.category === 'video' ? (
                    <video
                      src={selectedAsset.url}
                      controls
                      autoPlay
                      loop
                      className="w-full h-full object-contain rounded-md"
                    />
                  ) : (
                    <div className="md:col-span-2 relative bg-muted/30 rounded-lg">
                {(selectedAsset.gcs_path.endsWith('.mp4') || selectedAsset.gcs_path.endsWith('.webm')) ? (
                  <video
                    src={selectedAsset.url}
                    controls
                    autoPlay
                    loop
                    className="w-full h-full object-contain rounded-md"
                  />
                ) : (
                  <Image src={selectedAsset.url} alt={selectedAsset.name} fill sizes="(max-width: 768px) 100vw, 66vw" className="object-contain rounded-md" />
                )}
              </div>
                  )}
                </div>
                <div className="space-y-6">
                  <div>
                    <h4 className="font-semibold mb-2 flex items-center"><Pencil className="mr-2 h-4 w-4 text-muted-foreground" /> Name</h4>
                    <Input
                      value={editingAsset.name || ''}
                      onChange={(e) => setEditingAsset({ ...editingAsset, name: e.target.value })}
                    />
                  </div>
                  <div>
                    <h4 className="font-semibold mb-2 flex items-center"><Folder className="mr-2 h-4 w-4 text-muted-foreground" /> Campaign</h4>
                    <Input
                      value={editingAsset.campaign || ''}
                      onChange={(e) => setEditingAsset({ ...editingAsset, campaign: e.target.value, tags: [e.target.value] })}
                    />
                  </div>
                  <div>
                    <h4 className="font-semibold mb-2 flex items-center"><Tag className="mr-2 h-4 w-4 text-muted-foreground" /> Tags</h4>
                    <Input
                      value={(editingAsset.tags || []).join(', ')}
                      onChange={(e) => setEditingAsset({ ...editingAsset, tags: e.target.value.split(',').map(t => t.trim()) })}
                      placeholder="Add tags, comma separated"
                    />
                    <p className="text-xs text-muted-foreground mt-1">The first tag is used as the category.</p>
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
              <DialogFooter className="!justify-between">
                <div>
                  <Button variant="destructive" onClick={() => setIsDeleteAlertOpen(true)}>
                    <Trash2 className="mr-2 h-4 w-4" />
                    Delete Asset
                  </Button>
                </div>
                <div className="flex gap-2">
                  <Button variant="outline" onClick={() => setSelectedAsset(null)}>Close</Button>
                  <Button onClick={handleSaveChanges}>Save Changes</Button>
                </div>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        )}
      </div>
      <AlertDialog open={isDeleteAlertOpen} onOpenChange={setIsDeleteAlertOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Are you absolutely sure?</AlertDialogTitle>
            <AlertDialogDescription>
              This action cannot be undone. This will permanently delete the asset
              and all its versions from storage.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction onClick={handleDeleteAsset}>Continue</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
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

    const formData = new FormData();
    formData.append('file', file);
    formData.append('name', name);
    formData.append('category', category);

    try {
      const response = await fetch(`${API_URL}/api/v1/assets/upload`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to upload asset');
      }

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
    onClose();
  }

  return (
    <Dialog open={isOpen} onOpenChange={handleClose}>
      <DialogContent>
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
            <Input id="category" value={category} onChange={(e) => setCategory(e.target.value)} placeholder="e.g., 'Logos'" required />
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
                  <Image src={preview} alt="File preview" width={150} height={150} className="mx-auto rounded-md object-contain" />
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
