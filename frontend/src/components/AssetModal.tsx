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
import type { AssetGroup, Guideline, AssetEvaluation } from '@/lib/types';
import { assetsAPI } from '@/lib/api/assets';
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
import { TagInput } from '@/components/ui/tag-input';
import { Badge } from '@/components/ui/badge';
import Image from 'next/image';
import { Sparkles, Loader2, Download, Pencil, Trash2, Folder, Tag, Wand2, Film, Video } from 'lucide-react';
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
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import { useToast } from '@/hooks/use-toast';

interface AssetModalProps {
  asset: AssetGroup | null;
  guidelines: Guideline[];
  onClose: () => void;
  onAssetUpdate?: (updatedAsset: AssetGroup) => void;
  onAssetDelete?: (assetId: string) => void;
  isEditMode?: boolean;
  onRefineImage?: () => void;
  onCreateVideoWithAsset?: (frameType: 'start' | 'end') => void;
}

export function AssetModal({ 
  asset, 
  guidelines, 
  onClose, 
  onAssetUpdate, 
  onAssetDelete,
  isEditMode = false,
  onRefineImage,
  onCreateVideoWithAsset
}: AssetModalProps) {
  const { toast } = useToast();
  const [selectedGuidelineId, setSelectedGuidelineId] = useState<string>('');
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [evaluationResult, setEvaluationResult] = useState<AssetEvaluation | null>(null);
  const [editingAsset, setEditingAsset] = useState<Partial<AssetGroup> | null>(null);
  const [currentAsset, setCurrentAsset] = useState<AssetGroup | null>(asset);
  const [isEditing, setIsEditing] = useState(isEditMode);
  const [isDeleteAlertOpen, setIsDeleteAlertOpen] = useState(false);

  useEffect(() => {
    if (asset) {
      setEvaluationResult(asset.evaluation_score ?? null);
      setEditingAsset({ ...asset });
      setCurrentAsset(asset);
      setIsEditing(isEditMode);
      // Debug log to check asset details
      console.log('Asset details:', {
        name: asset.name,
        category: asset.category,
        gcs_path: asset.active_version.gcs_path,
        hasRefineImage: !!onRefineImage,
        hasCreateVideo: !!onCreateVideoWithAsset
      });
    }
  }, [asset, isEditMode]);

  useEffect(() => {
    if (guidelines.length > 0 && !selectedGuidelineId) {
      setSelectedGuidelineId(guidelines[0].guideline_id);
    }
  }, [guidelines, selectedGuidelineId]);

  if (!asset || !currentAsset) {
    return null;
  }

  const handleScoreAsset = async () => {
    if (!asset || !selectedGuidelineId) {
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
        asset.id,
        [selectedGuideline],
        '' // Additional guidance can be added later if needed
      );

      setEvaluationResult(result);
      
      const updatedAsset = {
        ...asset,
        evaluation_score: result,
      };

      if (onAssetUpdate) {
        onAssetUpdate(updatedAsset);
      }

      toast({
        title: "Evaluation Complete",
        description: `Asset scored ${(result.final_score * 100).toFixed(1)}% against the selected guideline.`,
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

  const handleSaveChanges = async () => {
    if (!editingAsset || !asset) return;

    try {
      const updatedGroup: AssetGroup = await assetsAPI.updateAssetGroup(asset.id, {
        name: editingAsset.name || '',
        category: editingAsset.category || '',
        tags: editingAsset.tags || [],
      });
      
      // Update both the current asset and editing state with the new data
      setCurrentAsset(updatedGroup);
      setEditingAsset(updatedGroup);
      
      if (onAssetUpdate) {
        onAssetUpdate(updatedGroup);
      }
      
      setIsEditing(false);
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
    if (!asset) return;

    try {
      await assetsAPI.deleteAssetGroup(asset.id);
      
      if (onAssetDelete) {
        onAssetDelete(asset.id);
      }
      
      onClose();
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

  const handleDownloadAsset = async () => {
    if (!asset) return;

    try {
      const fileExtension = asset.active_version.gcs_path.split('.').pop() || 'png';
      const fileName = `${asset.name.replace(/[^a-zA-Z0-9]/g, '_')}.${fileExtension}`;

      const response = await fetch(asset.active_version.url);
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = fileName;
      document.body.appendChild(anchor);
      anchor.click();
      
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
      <Dialog open={!!asset} onOpenChange={onClose}>
        <DialogContent className="max-w-5xl max-h-[90vh] flex flex-col overflow-hidden">
        <DialogHeader className="flex-shrink-0">
          <DialogTitle className="font-headline text-2xl flex items-center">
            {isEditing ? (
              <>
                <Pencil className="h-6 w-6 mr-3 text-muted-foreground" />
                Edit Asset
              </>
            ) : (
              currentAsset.name
            )}
          </DialogTitle>
          <DialogDescription>
            {isEditing ? 'Modify the details and alignment score for your asset.' : currentAsset.category}
          </DialogDescription>
        </DialogHeader>
        <Separator className="flex-shrink-0" />
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 flex-1 overflow-y-auto pr-2 pb-4">
          <div className="lg:col-span-2 relative bg-muted/30 rounded-lg h-[300px] sm:h-[350px] md:h-[400px] lg:h-[450px]">
            {(currentAsset.active_version.gcs_path.endsWith('.mp4') || currentAsset.active_version.gcs_path.endsWith('.webm')) ? (
              <video
                src={currentAsset.active_version.url}
                controls
                autoPlay
                loop
                className="w-full h-full object-contain rounded-md"
                style={{ objectPosition: 'center' }}
              />
            ) : (
              <Image src={currentAsset.active_version.url} alt={currentAsset.name} fill sizes="(max-width: 768px) 100vw, 66vw" className="object-contain rounded-md" style={{ objectPosition: 'center' }}/>
            )}
          </div>
          <div className="space-y-6">
            {!isEditing && (
              <>
                {currentAsset.category && (
                  <div>
                    <h4 className="font-semibold mb-2 flex items-center"><Folder className="mr-2 h-4 w-4 text-muted-foreground" /> Category</h4>
                    <div className="flex flex-wrap gap-1">
                      <Badge variant="secondary">{currentAsset.category}</Badge>
                    </div>
                  </div>
                )}
                {currentAsset.tags && currentAsset.tags.length > 0 && (
                  <div>
                    <h4 className="font-semibold mb-2 flex items-center"><Tag className="mr-2 h-4 w-4 text-muted-foreground" /> Tags</h4>
                    <div className="flex flex-wrap gap-1">
                      {currentAsset.tags.map((tag, index) => (
                        <Badge key={index} variant="outline">{tag}</Badge>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
            {isEditing && editingAsset && (
              <>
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
                    value={editingAsset.category || ''}
                    onChange={(e) => setEditingAsset({ ...editingAsset, category: e.target.value })}
                  />
                </div>
                <div>
                  <h4 className="font-semibold mb-2 flex items-center"><Tag className="mr-2 h-4 w-4 text-muted-foreground" /> Tags</h4>
                  <TagInput
                    tags={editingAsset.tags || []}
                    onChange={(tags) => setEditingAsset({ ...editingAsset, tags })}
                    placeholder="Add tags..."
                  />
                </div>
                <Separator />
              </>
            )}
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
                {evaluationResult && !isEvaluating && (
                  <Card>
                    <CardContent className="p-4 space-y-3">
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-lg">Score: {Math.round(evaluationResult.final_score * 100)}%</span>
                        <Progress value={evaluationResult.final_score * 100} className="w-2/3" />
                      </div>
                    </CardContent>
                  </Card>
                )}
              </div>
            </div>
          </div>
          {evaluationResult && evaluationResult.guideline_verdicts && evaluationResult.guideline_verdicts.length > 0 && (
            <div className="lg:col-span-3">
              <Card>
                <CardHeader>
                  <CardTitle>Detailed Evaluation Results</CardTitle>
                </CardHeader>
                <CardContent className="max-h-[300px] overflow-y-auto">
                  <Accordion type="single" collapsible className="w-full">
                    {evaluationResult.guideline_verdicts.map((guidelineVerdict, index) => {
                      const guideline = guidelines.find(g => g.guideline_id === guidelineVerdict.guideline_id);
                      return (
                        <AccordionItem value={`item-${index}`} key={guidelineVerdict.guideline_id}>
                          <AccordionTrigger>
                            <div className="flex justify-between items-center w-full pr-4">
                              <span className="font-semibold text-left">{guideline ? guideline.name : 'Prompt Adherence and Quality'}</span>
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
                                      <p><strong>Verdict:</strong> {verdict.verdict}</p>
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
        <DialogFooter className="!justify-between flex-shrink-0 mt-4">
          <div className="flex gap-2">
            {onAssetDelete && (
              <Button variant="destructive" onClick={() => setIsDeleteAlertOpen(true)}>
                <Trash2 className="mr-2 h-4 w-4" />
                Delete Asset
              </Button>
            )}
            <Button variant="outline" onClick={handleDownloadAsset}>
              <Download className="mr-2 h-4 w-4" />
              Download
            </Button>
            {/* Show refine and video creation buttons for image assets */}
            {(currentAsset.category.toLowerCase() === 'image' || 
              (!currentAsset.active_version.gcs_path.endsWith('.mp4') && 
               !currentAsset.active_version.gcs_path.endsWith('.webm') &&
               !currentAsset.active_version.gcs_path.endsWith('.mov'))) && (
              <>
                {onRefineImage && (
                  <Button variant="outline" onClick={onRefineImage}>
                    <Wand2 className="mr-2 h-4 w-4" />
                    Refine Image
                  </Button>
                )}
                {onCreateVideoWithAsset && (
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <Button variant="outline">
                        <Film className="mr-2 h-4 w-4" />
                        Create Video
                      </Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent>
                      <DropdownMenuItem onClick={() => onCreateVideoWithAsset('start')}>
                        <Video className="mr-2 h-4 w-4" />
                        Use as Start Frame
                      </DropdownMenuItem>
                      <DropdownMenuItem onClick={() => onCreateVideoWithAsset('end')}>
                        <Film className="mr-2 h-4 w-4" />
                        Use as End Frame
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                )}
              </>
            )}
          </div>
          <div className="flex gap-2">
            {isEditing ? (
              <>
                <Button variant="outline" onClick={() => { setIsEditing(false); setEditingAsset({ ...currentAsset }); }}>Cancel</Button>
                <Button onClick={handleSaveChanges}>Save Changes</Button>
              </>
            ) : (
              <>
                {onAssetUpdate && (
                  <Button variant="outline" onClick={() => setIsEditing(true)}>Edit</Button>
                )}
                <Button onClick={onClose}>Close</Button>
              </>
            )}
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
    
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