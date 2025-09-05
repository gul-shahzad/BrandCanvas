'use client';

import { useState, useEffect, useRef } from 'react';
import type { Asset, AssetGroup, Guideline, AssetEvaluation } from '@/lib/types';
import { assetsAPI } from '@/lib/api/assets';
import { guidelinesAPI } from '@/lib/api/guidelines';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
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
import { PlusCircle, Trash2, Tag, Folder, Sparkles, UploadCloud, X, Pencil, Loader2, Play, CheckCircle2, XCircle, Download } from 'lucide-react';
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
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from '@/components/ui/accordion';
import { useToast } from '@/hooks/use-toast';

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
    tags: [group.category],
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
  const [assets, setAssets] = useState<Asset[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedAsset, setSelectedAsset] = useState<Asset | null>(null);
  const [editingAsset, setEditingAsset] = useState<Partial<Asset> | null>(null);
  const [isDeleteAlertOpen, setIsDeleteAlertOpen] = useState(false);
  const [filterTag, setFilterTag] = useState('');
  const [filterCategory, setFilterCategory] = useState('all');
  const [isUploadModalOpen, setIsUploadModalOpen] = useState(false);
  const [guidelines, setGuidelines] = useState<Guideline[]>([]);
  const [selectedGuidelineId, setSelectedGuidelineId] = useState<string>('');
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [evaluationResult, setEvaluationResult] = useState<AssetEvaluation | null>(null);
  const { toast } = useToast();

  const fetchAssets = async () => {
    try {
      setIsLoading(true);
      setError(null);
      const data: AssetGroup[] = await assetsAPI.listAssetGroups();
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
    fetchGuidelines();
  }, []);

  const fetchGuidelines = async () => {
    try {
      const data = await guidelinesAPI.listGuidelines();
      setGuidelines(data);
      if (data.length > 0) {
        setSelectedGuidelineId(data[0].guideline_id);
      }
    } catch (err) {
      console.error('Error fetching guidelines:', err);
    }
  };

  const handleSelectAsset = (asset: Asset) => {
    setSelectedAsset(asset);
    setEditingAsset({ ...asset });
    setEvaluationResult((asset as any).evaluation ?? null);
  };

  const handleSaveChanges = async () => {
    if (!editingAsset || !selectedAsset) return;

    try {
      const updatedGroup: AssetGroup = await assetsAPI.updateAssetGroup(selectedAsset.id, {
        name: editingAsset.name || '',
        category: editingAsset.category || editingAsset.campaign || '',
      });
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
      await assetsAPI.deleteAssetGroup(selectedAsset.id);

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


  const allCategories = ['all', ...Array.from(new Set(assets.map(a => a.category)))];

  const filteredAssets = assets.filter(asset => {
    const tagMatch = filterTag ? asset.tags.some(tag => tag.toLowerCase().includes(filterTag.toLowerCase())) : true;
    const categoryMatch = filterCategory !== 'all' ? asset.category === filterCategory : true;
    return tagMatch && categoryMatch;
  });

  const handleScoreAsset = async () => {
    if (!selectedAsset || !selectedGuidelineId) {
      toast({
        title: "Error",
        description: "Please select a guideline before running the evaluation.",
        variant: "destructive",
      });
      return;
    }

    setIsEvaluating(true);
    setEvaluationResult(null);

    try {
      const selectedGuideline = guidelines.find(g => g.guideline_id === selectedGuidelineId);
      if (!selectedGuideline) {
        throw new Error('Selected guideline not found');
      }

      const result = await assetsAPI.evaluateAsset(
        selectedAsset.id,
        [selectedGuideline],
        '' // Additional guidance can be added later if needed
      );

      setEvaluationResult(result);
      
      // Update the selected asset with the evaluation score
      const newScore = result.final_score;
      const guidelineVerdict = result.guideline_verdicts.find(v => v.guideline_id === selectedGuidelineId);
      
      const updatedAsset = {
        ...selectedAsset,
        alignmentScore: {
          score: newScore,
          justification: guidelineVerdict ? 
            `Evaluated against ${selectedGuideline.name}. Mean score: ${(guidelineVerdict.mean_score * 100).toFixed(1)}%` :
            `Overall score: ${(newScore * 100).toFixed(1)}%`,
          guidelineId: selectedGuidelineId,
        },
        evaluation: result,
      };

      setSelectedAsset(updatedAsset as Asset);
      setAssets(assets.map(a => a.id === (updatedAsset as Asset).id ? (updatedAsset as Asset) : a));

      toast({
        title: "Evaluation Complete",
        description: `Asset scored ${(newScore * 100).toFixed(1)}% against the selected guideline.`,
      });
    } catch (err) {
      toast({
        title: "Evaluation Failed",
        description: err instanceof Error ? err.message : 'An error occurred during evaluation',
        variant: "destructive",
      });
    } finally {
      setIsEvaluating(false);
    }
  };

  const handleDownloadAsset = async () => {
    if (!selectedAsset) return;

    try {
      // Extract filename from the asset name or URL
      const fileExtension = selectedAsset.gcs_path.split('.').pop() || 'png';
      const fileName = `${selectedAsset.name.replace(/[^a-zA-Z0-9]/g, '_')}.${fileExtension}`;

      // Create a temporary anchor element to trigger download
      const response = await fetch(selectedAsset.url);
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = fileName;
      document.body.appendChild(anchor);
      anchor.click();
      
      // Cleanup
      document.body.removeChild(anchor);
      window.URL.revokeObjectURL(url);

      toast({
        title: "Download Started",
        description: `Downloading ${fileName}`,
      });
    } catch (err) {
      toast({
        title: "Download Failed",
        description: err instanceof Error ? err.message : 'Failed to download asset',
        variant: "destructive",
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
              <Card key={asset.id} className="overflow-hidden cursor-pointer hover:shadow-lg transition-shadow group" onClick={() => handleSelectAsset(asset)}>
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
              setEvaluationResult(null);
            }
          }}>
            <DialogContent className="max-w-4xl flex flex-col">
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
                  {(selectedAsset.gcs_path.endsWith('.mp4') || selectedAsset.gcs_path.endsWith('.webm')) ? (
                    <video
                      src={selectedAsset.url}
                      controls
                      autoPlay
                      loop
                      className="w-full object-contain rounded-md"
                      style={{ objectPosition: 'top' }}
                    />
                  ) : (
                    <Image src={selectedAsset.url} alt={selectedAsset.name} fill sizes="(max-width: 768px) 100vw, 66vw" className="object-contain rounded-md" style={{ objectPosition: 'top' }}/>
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
                    <h4 className="font-semibold mb-2 flex items-center"><Folder className="mr-2 h-4 w-4 text-muted-foreground" /> Category</h4>
                    <Input
                      value={editingAsset.category || editingAsset.campaign || ''}
                      onChange={(e) => setEditingAsset({ ...editingAsset, category: e.target.value, campaign: e.target.value, tags: [e.target.value] })}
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
                      <Select value={selectedGuidelineId} onValueChange={setSelectedGuidelineId}>
                        <SelectTrigger>
                          <SelectValue placeholder="Select Guideline..." />
                        </SelectTrigger>
                        <SelectContent>
                          {guidelines.length === 0 ? (
                            <SelectItem value="none" disabled>No guidelines available</SelectItem>
                          ) : (
                            guidelines.map(guideline => (
                              <SelectItem key={guideline.guideline_id} value={guideline.guideline_id}>
                                {guideline.name}
                              </SelectItem>
                            ))
                          )}
                        </SelectContent>
                      </Select>
                      <Button 
                        onClick={handleScoreAsset} 
                        className="w-full" 
                        disabled={isEvaluating || guidelines.length === 0}
                      >
                        {isEvaluating ? (
                          <>
                            <Loader2 className="mr-2 h-4 w-4 animate-spin" /> 
                            Evaluating...
                          </>
                        ) : (
                          <>
                            <Sparkles className="mr-2 h-4 w-4" /> 
                            Run Alignment Check
                          </>
                        )}
                      </Button>
                      {isEvaluating && (
                        <Card className="border-blue-200 bg-blue-50/50">
                          <CardContent className="p-4">
                            <div className="flex items-center space-x-3">
                              <Loader2 className="h-5 w-5 animate-spin text-blue-600" />
                              <div>
                                <p className="text-sm font-medium text-blue-900">Evaluating asset...</p>
                                <p className="text-xs text-blue-700">This may take a moment</p>
                              </div>
                            </div>
                          </CardContent>
                        </Card>
                      )}
                      {selectedAsset.alignmentScore && !isEvaluating && (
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
                {evaluationResult && evaluationResult.guideline_verdicts && evaluationResult.guideline_verdicts.length > 0 && (
                  <div className="md:col-span-3">
                    <Card>
                      <CardHeader>
                        <CardTitle>Detailed Evaluation Results</CardTitle>
                      </CardHeader>
                      <CardContent className="max-h-[400px] overflow-y-auto">
                        <Accordion type="single" collapsible className="w-full">
                          {evaluationResult.guideline_verdicts.map((guidelineVerdict, index) => {
                            const guideline = guidelines.find(g => g.guideline_id === guidelineVerdict.guideline_id);
                            return (
                              <AccordionItem value={`item-${index}`} key={guidelineVerdict.guideline_id}>
                                <AccordionTrigger>
                                  <div className="flex justify-between items-center w-full pr-4">
                                    <span className="font-semibold text-left">{guideline ? guideline.name : 'Unknown Guideline'}</span>
                                    <div className="flex items-center gap-2">
                                      <span className="text-sm text-muted-foreground">Mean Score:</span>
                                      <Badge variant={guidelineVerdict.mean_score > 0.8 ? 'default' : 'destructive'}>
                                        {Math.round(guidelineVerdict.mean_score * 100)}%
                                      </Badge>
                                    </div>
                                  </div>
                                </AccordionTrigger>
                                <AccordionContent>
                                  <ul className="space-y-3 pt-2">
                                    {guidelineVerdict.verdicts.map((verdict, vIndex) => (
                                      <li key={vIndex} className="flex items-start p-4 border rounded-lg bg-muted/50">
                                        <div className="space-y-2 flex-1">
                                          <p className="font-semibold leading-snug">{verdict.question}</p>
                                          <div className="text-sm text-muted-foreground space-y-1">
                                            <p><strong>Verdit:</strong> {verdict.verdict}</p>
                                            <p><strong>Justification:</strong> {verdict.justification}</p>
                                          </div>
                                        </div>
                                      </li>
                                    ))}
                                  </ul>
                                </AccordionContent>
                              </AccordionItem>
                            );
                          })}
                        </Accordion>
                      </CardContent>
                    </Card>
                  </div>
                )}
              </div>
              <DialogFooter className="!justify-between">
                <div className="flex gap-2">
                  <Button variant="destructive" onClick={() => setIsDeleteAlertOpen(true)}>
                    <Trash2 className="mr-2 h-4 w-4" />
                    Delete Asset
                  </Button>
                  <Button variant="outline" onClick={handleDownloadAsset}>
                    <Download className="mr-2 h-4 w-4" />
                    Download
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

    try {
      await assetsAPI.uploadAsset(file, name, category);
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
