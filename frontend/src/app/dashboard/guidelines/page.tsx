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

import { useState, useEffect, useRef } from 'react';
import type { Guideline, Criteria, Category } from '@/lib/types';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import { PlusCircle, Upload, Pencil, X, Trash2 } from 'lucide-react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogDescription } from '@/components/ui/dialog';
import { Textarea } from '@/components/ui/textarea';
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { guidelinesAPI, GuidelineUpdateRequest } from '@/lib/api/guidelines';
import { DropdownMenu, DropdownMenuCheckboxItem, DropdownMenuContent, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from '@/components/ui/dropdown-menu';
import { Category as CategoryEnum } from '@/lib/types';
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
import { GuidelineProcessingModal } from '@/components/GuidelineProcessingModal';
import { uploadsAPI } from '@/lib/api/uploads';
import { Progress } from '@/components/ui/progress';

export default function GuidelinesPage() {
  const [guidelines, setGuidelines] = useState<Guideline[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isUploadDialogOpen, setIsUploadDialogOpen] = useState(false);
  const [editingGuideline, setEditingGuideline] = useState<Guideline | null>(null);

  const fetchGuidelines = async () => {
    try {
      setIsLoading(true);
      setError(null);
      const data = await guidelinesAPI.listGuidelines();
      setGuidelines(data);
    } catch (err) {
      const mockCriteria: Criteria[] = [
        { criterion_id: '1', name: 'Logo Usage', criterion_value: 'Check for clear space around logo.', severity: 'High' },
        { criterion_id: '2', name: 'Color Palette', criterion_value: 'Verify colors against brand palette.', severity: 'High' }
      ];
      const mockGuidelines: Guideline[] = [
        { guideline_id: '1', guideline_version_id: '1.0', name: 'Primary Brand Guidelines', description: 'Core color and logo usage rules.', file_uri: '', applicable_categories: [CategoryEnum.IMAGE, CategoryEnum.VIDEO], created_at: new Date().toISOString(), criteria: mockCriteria },
        { guideline_id: '2', guideline_version_id: '1.0', name: 'Social Media Kit', description: 'Guidelines for social media platforms.', file_uri: '', applicable_categories: [CategoryEnum.IMAGE, CategoryEnum.VIDEO, CategoryEnum.LINKEDIN_POST], created_at: new Date().toISOString(), criteria: mockCriteria }
      ];
      setGuidelines(mockGuidelines);
      setError(err instanceof Error ? err.message : 'An unknown error occurred');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchGuidelines();
  }, []);

  console.log(guidelines)

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold font-headline tracking-tight">Brand Guidelines</h1>
          <p className="text-muted-foreground">Manage and process your brand identity documents.</p>
        </div>
        <Button size="lg" onClick={() => setIsUploadDialogOpen(true)}>
          <PlusCircle className="mr-2 h-5 w-5" />
          Add Guideline
        </Button>
      </div>

      {isLoading ? (
        <div className="text-center py-10">
          <p>Loading guidelines...</p>
        </div>
      ) : error ? (
        <div className="text-center py-10 text-red-500">
          <p>Error fetching guidelines: {error}. Displaying mock data.</p>
        </div>
      ) : null}

      <div className="grid gap-6">
        {guidelines.map(guideline => (
          <Card key={guideline.guideline_id}>
            <CardHeader>
              <div className="flex justify-between items-start">
                <div>
                  <CardTitle>{guideline.name}</CardTitle>
                  <div className="flex flex-wrap gap-2 mt-2">
                    {guideline.applicable_categories.map(cat => <Badge key={cat} variant="outline">{cat}</Badge>)}                  </div>
                </div>
                <Button variant="ghost" size="icon" onClick={() => setEditingGuideline(guideline)}>
                  <Pencil className="h-4 w-4" />
                </Button>
              </div>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-muted-foreground">{guideline.description}</p>
              <Accordion type="single" collapsible className="w-full mt-4">
                <AccordionItem value="item-1">
                  <AccordionTrigger>Evaluation Criteria</AccordionTrigger>
                  <AccordionContent>
                    <div className="space-y-2 pr-2">
                      {guideline.criteria?.map(c => (
                        <div key={c.criterion_id} className="p-3 border rounded-md bg-muted/50">
                          <div className="font-semibold flex justify-between items-center">
                            {c.name} <Badge variant="secondary">{c.severity}</Badge>
                          </div>
                          <p className="text-sm text-muted-foreground mt-1">{c.criterion_value}</p>
                        </div>
                      ))}
                    </div>
                  </AccordionContent>
                </AccordionItem>
              </Accordion>
            </CardContent>
          </Card>
        ))}
      </div>

      <UploadGuidelineDialog
        isOpen={isUploadDialogOpen}
        onClose={() => setIsUploadDialogOpen(false)}
        onUploadSuccess={() => {
          setIsUploadDialogOpen(false);
          fetchGuidelines();
        }}
      />

      <EditGuidelineDialog
        isOpen={!!editingGuideline}
        onClose={() => setEditingGuideline(null)}
        guideline={editingGuideline}
        onUpdateSuccess={() => {
          setEditingGuideline(null);
          fetchGuidelines();
          alert("Guideline updated successfully.");
        }}
        onDeleteSuccess={() => {
          setEditingGuideline(null);
          fetchGuidelines();
        }}
      />

    </div>
  );
}

interface UploadGuidelineDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onUploadSuccess: () => void;
}

function UploadGuidelineDialog({ isOpen, onClose, onUploadSuccess }: UploadGuidelineDialogProps) {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [applicableCategories, setApplicableCategories] = useState<Set<Category>>(new Set());
  const [file, setFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [processingGuidelineId, setProcessingGuidelineId] = useState<string | null>(null);
  const [isProcessingModalOpen, setIsProcessingModalOpen] = useState(false);

  useEffect(() => {
    if (!isOpen) {
      setName('');
      setDescription('');
      setApplicableCategories(new Set());
      setFile(null);
      setError(null);
      setIsUploading(false);
      setUploadProgress(0);
    }
  }, [isOpen]);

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

  const handleRemoveFile = (e: React.MouseEvent) => {
    e.stopPropagation();
    setFile(null);
    if(fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  }

  const handleCategoryToggle = (category: Category) => {
    setApplicableCategories(prev => {
        const newSet = new Set(prev);
        if (newSet.has(category)) {
            newSet.delete(category);
        } else {
            newSet.add(category);
        }
        return newSet;
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !name || !description) {
      setError('Please fill in all fields and select a file.');
      return;
    }

    setIsUploading(true);
    setError(null);
    setUploadProgress(0);

    try {
      // 1. Get signed URL
      const { signed_url, gcs_url } = await uploadsAPI.getSignedUrl(file, file.name);

      // 2. Upload to GCS
      await uploadsAPI.uploadFileToGCS(signed_url, file, (progress) => {
        setUploadProgress(progress);
      });

      // 3. Create guideline from GCS
      const guideline = await guidelinesAPI.createGuidelineFromGCS({
        name,
        description,
        applicable_categories: Array.from(applicableCategories),
        gcs_path: gcs_url,
        content_type: file.type,
      });

      // Close upload dialog and open processing modal
      onClose();
      setProcessingGuidelineId(guideline.guideline_id);
      setIsProcessingModalOpen(true);
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'An unknown error occurred';
      setError(errorMessage);
      alert(`Upload Failed: ${errorMessage}`);
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent onInteractOutside={(e) => e.preventDefault()}>
        <DialogHeader>
          <DialogTitle className="font-headline text-2xl">Upload New Guideline</DialogTitle>
          <DialogDescription>
            Provide the details for your new brand guideline.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="name">Guideline Name</Label>
            <Input id="name" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g., 'Q4 Marketing Kit'" required />
          </div>
          <div className="space-y-2">
            <Label htmlFor="description">Description</Label>
            <Textarea id="description" value={description} onChange={(e) => setDescription(e.target.value)} placeholder="A brief description of the guideline." required />
          </div>
          <div className="space-y-2">
            <Label>Applicable Categories</Label>
            <DropdownMenu>
                <DropdownMenuTrigger asChild>
                    <Button variant="outline" className="w-full justify-start font-normal">
                        <PlusCircle className="mr-2 h-4 w-4" />
                        {applicableCategories.size > 0
                            ? `${applicableCategories.size} categories selected`
                            : 'Select categories...'}
                    </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent className="w-[--radix-dropdown-menu-trigger-width]">
                    <DropdownMenuLabel>Apply to Categories</DropdownMenuLabel>
                    <DropdownMenuSeparator />
                    {Object.values(CategoryEnum).map(cat => (
                        <DropdownMenuCheckboxItem
                            key={cat}
                            checked={applicableCategories.has(cat)}
                            onCheckedChange={() => handleCategoryToggle(cat)}
                        >
                            {cat}
                        </DropdownMenuCheckboxItem>
                    ))}
                </DropdownMenuContent>
            </DropdownMenu>
          </div>
          <div className="space-y-2">
            <Label>Guideline File</Label>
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
                accept=".pdf,.txt,.md"
              />
              {file ? (
                <>
                  <p className="text-sm text-muted-foreground break-all">{file.name}</p>
                  <Button variant="ghost" size="icon" className="absolute top-2 right-2" onClick={handleRemoveFile}>
                    <X className="h-4 w-4" />
                  </Button>
                </>
              ) : (
                <div className="flex flex-col items-center gap-2 text-muted-foreground">
                  <Upload className="h-10 w-10" />
                  <span>Drag & drop a file or click to select</span>
                  <span className="text-xs">PDF, TXT, or MD up to 1GB</span>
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
            <Button type="button" variant="outline" onClick={onClose} disabled={isUploading}>
              Cancel
            </Button>
            <Button type="submit" disabled={isUploading || !file || !name || !description}>
              {isUploading ? 'Processing...' : 'Process with AI'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
      <GuidelineProcessingModal
        isOpen={isProcessingModalOpen}
        onClose={() => setIsProcessingModalOpen(false)}
        guidelineId={processingGuidelineId}
        onProcessingComplete={() => {
          onUploadSuccess();
        }}
        onProcessingFailed={() => {
          alert('Guideline processing failed. Please try again.');
        }}
        guidelineName={name}
      />
    </Dialog>
  );
}

interface EditGuidelineDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onUpdateSuccess: () => void;
  onDeleteSuccess: () => void;
  guideline: Guideline | null;
}

function EditGuidelineDialog({ isOpen, onClose, onUpdateSuccess, onDeleteSuccess, guideline }: EditGuidelineDialogProps) {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [applicableCategories, setApplicableCategories] = useState<Set<Category>>(new Set());
  const [file, setFile] = useState<File | null>(null);
  const [isUpdating, setIsUpdating] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [isDeleteAlertOpen, setIsDeleteAlertOpen] = useState(false);

  useEffect(() => {
    if (guideline) {
      setName(guideline.name);
      setDescription(guideline.description);
      setApplicableCategories(new Set(guideline.applicable_categories));
    }
    if (!isOpen) {
      setFile(null);
      setError(null);
      setIsUpdating(false);
      setUploadProgress(0);
    }
  }, [guideline, isOpen]);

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

  const handleRemoveFile = (e: React.MouseEvent) => {
    e.stopPropagation();
    setFile(null);
    if(fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  }

  const handleCategoryToggle = (category: Category) => {
    setApplicableCategories(prev => {
        const newSet = new Set(prev);
        if (newSet.has(category)) {
            newSet.delete(category);
        } else {
            newSet.add(category);
        }
        return newSet;
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name || !description || !guideline) {
      setError('Name and description are required.');
      return;
    }

    setIsUpdating(true);
    setError(null);
    setUploadProgress(0);

    try {
      const request: GuidelineUpdateRequest = {
        name,
        description,
        applicable_categories: Array.from(applicableCategories),
      };

      if (file) {
        // 1. Get signed URL
        const { signed_url, gcs_url } = await uploadsAPI.getSignedUrl(file, file.name);

        // 2. Upload to GCS
        await uploadsAPI.uploadFileToGCS(signed_url, file, (progress) => {
          setUploadProgress(progress);
        });

        // 3. Add GCS path to request
        request.gcs_path = gcs_url;
        request.content_type = file.type;
      }

      await guidelinesAPI.updateGuideline(guideline.guideline_id, request);
      onUpdateSuccess();
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'An unknown error occurred';
      setError(errorMessage);
      alert(`Update Failed: ${errorMessage}`);
    } finally {
      setIsUpdating(false);
    }
  };

  const handleDelete = async () => {
    if (!guideline) return;

    try {
      await guidelinesAPI.deleteGuideline(guideline.guideline_id);
      setIsDeleteAlertOpen(false);
      onDeleteSuccess();
      onClose();
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'An unknown error occurred';
      alert(`Delete Failed: ${errorMessage}`);
    }
  };

  return (
    <>
      <Dialog open={isOpen} onOpenChange={onClose}>
        <DialogContent onInteractOutside={(e) => e.preventDefault()}>
          <DialogHeader>
            <DialogTitle className="font-headline text-2xl">Edit Guideline</DialogTitle>
            <DialogDescription>
              Update the details for your brand guideline. A new file upload will trigger a new evaluation.
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="edit-name">Guideline Name</Label>
              <Input id="edit-name" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g., 'Q4 Marketing Kit'" required />
            </div>
            <div className="space-y-2">
              <Label htmlFor="edit-description">Description</Label>
              <Textarea id="edit-description" value={description} onChange={(e) => setDescription(e.target.value)} placeholder="A brief description of the guideline." required />
            </div>
            <div className="space-y-2">
              <Label>Applicable Categories</Label>
              <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                      <Button variant="outline" className="w-full justify-start font-normal">
                          <PlusCircle className="mr-2 h-4 w-4" />
                          {applicableCategories.size > 0
                              ? `${applicableCategories.size} categories selected`
                              : 'Select categories...'}
                      </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent className="w-[--radix-dropdown-menu-trigger-width]">
                      <DropdownMenuLabel>Apply to Categories</DropdownMenuLabel>
                      <DropdownMenuSeparator />
                      {Object.values(CategoryEnum).map(cat => (
                          <DropdownMenuCheckboxItem
                              key={cat}
                              checked={applicableCategories.has(cat)}
                              onCheckedChange={() => handleCategoryToggle(cat)}
                          >
                              {cat}
                          </DropdownMenuCheckboxItem>
                      ))}
                  </DropdownMenuContent>
              </DropdownMenu>
            </div>
            <div className="space-y-2">
              <Label>Guideline File (Optional: upload to replace)</Label>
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
                  accept=".pdf,.txt,.md"
                />
                {file ? (
                  <>
                    <p className="text-sm text-muted-foreground break-all">{file.name}</p>
                    <Button variant="ghost" size="icon" className="absolute top-2 right-2" onClick={handleRemoveFile}>
                      <X className="h-4 w-4" />
                    </Button>
                  </>
                ) : (
                  <div className="flex flex-col items-center gap-2 text-muted-foreground">
                    <Upload className="h-10 w-10" />
                    <span>Drag & drop a new file or click to select</span>
                    <span className="text-xs">PDF, TXT, or MD up to 1GB</span>
                  </div>
                )}
              </div>
            </div>
            {isUpdating && file && (
              <div className="space-y-2">
                <Label>Upload Progress</Label>
                <Progress value={uploadProgress} />
                <p className="text-sm text-muted-foreground text-center">{uploadProgress}%</p>
              </div>
            )}
            {error && <p className="text-sm text-red-500">{error}</p>}
            <DialogFooter className="!justify-between">
              <div>
                <Button
                  type="button"
                  variant="destructive"
                  onClick={() => setIsDeleteAlertOpen(true)}
                >
                  <Trash2 className="mr-2 h-4 w-4" />
                  Delete
                </Button>
              </div>
              <div className="flex gap-2">
                <Button type="button" variant="outline" onClick={onClose} disabled={isUpdating}>
                  Cancel
                </Button>
                <Button type="submit" disabled={isUpdating || !name || !description}>
                  {isUpdating ? 'Updating...' : 'Update Guideline'}
                </Button>
              </div>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
      <AlertDialog open={isDeleteAlertOpen} onOpenChange={setIsDeleteAlertOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Are you absolutely sure?</AlertDialogTitle>
            <AlertDialogDescription>
              This action cannot be undone. This will permanently delete the guideline.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction onClick={handleDelete}>Continue</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
