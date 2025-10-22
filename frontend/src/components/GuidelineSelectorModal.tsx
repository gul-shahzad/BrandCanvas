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
import { Guideline } from '@/lib/types';
import { guidelinesAPI } from '@/lib/api/guidelines';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Checkbox } from '@/components/ui/checkbox';
import { Badge } from '@/components/ui/badge';
import { useToast } from '@/hooks/use-toast';
import { ShieldCheck, Loader2, FileText } from 'lucide-react';

interface GuidelineSelectorModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectGuidelines: (guidelines: Guideline[]) => void;
  existingGuidelineIds: string[];
  campaignId: string;
}

export function GuidelineSelectorModal({
  isOpen,
  onClose,
  onSelectGuidelines,
  existingGuidelineIds,
  campaignId,
}: GuidelineSelectorModalProps) {
  const { toast } = useToast();
  const [availableGuidelines, setAvailableGuidelines] = useState<Guideline[]>([]);
  const [selectedGuidelines, setSelectedGuidelines] = useState<Set<string>>(new Set());
  const [isLoading, setIsLoading] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (isOpen) {
      fetchAvailableGuidelines();
    }
  }, [isOpen]);

  const fetchAvailableGuidelines = async () => {
    try {
      setIsLoading(true);
      const guidelines = await guidelinesAPI.listGuidelines();
      
      // Filter out guidelines that are already in this campaign
      const filteredGuidelines = guidelines.filter(
        (guideline) => !existingGuidelineIds.includes(guideline.guideline_id)
      );
      
      setAvailableGuidelines(filteredGuidelines);
    } catch (error) {
      console.error('Failed to fetch guidelines:', error);
      toast({
        variant: 'destructive',
        title: 'Error',
        description: 'Failed to load available guidelines',
      });
    } finally {
      setIsLoading(false);
    }
  };

  const handleGuidelineToggle = (guidelineId: string) => {
    const newSelected = new Set(selectedGuidelines);
    if (newSelected.has(guidelineId)) {
      newSelected.delete(guidelineId);
    } else {
      newSelected.add(guidelineId);
    }
    setSelectedGuidelines(newSelected);
  };

  const handleSubmit = () => {
    const guidelinesToAdd = availableGuidelines.filter((guideline) =>
      selectedGuidelines.has(guideline.guideline_id)
    );
    
    if (guidelinesToAdd.length === 0) {
      toast({
        variant: 'destructive',
        title: 'No guidelines selected',
        description: 'Please select at least one guideline to add',
      });
      return;
    }

    onSelectGuidelines(guidelinesToAdd);
    setSelectedGuidelines(new Set());
    onClose();
  };

  const handleCancel = () => {
    setSelectedGuidelines(new Set());
    onClose();
  };

  return (
    <Dialog open={isOpen} onOpenChange={handleCancel}>
      <DialogContent className="max-w-3xl max-h-[80vh]">
        <DialogHeader>
          <DialogTitle>Add Guidelines to Campaign</DialogTitle>
          <DialogDescription>
            Select brand guidelines to apply to this campaign for evaluation.
          </DialogDescription>
        </DialogHeader>

        {isLoading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
          </div>
        ) : availableGuidelines.length === 0 ? (
          <div className="text-center py-8">
            <ShieldCheck className="h-12 w-12 mx-auto text-muted-foreground mb-4" />
            <p className="text-muted-foreground">
              No available guidelines found. You may need to create guidelines first.
            </p>
          </div>
        ) : (
          <ScrollArea className="h-[400px] pr-4">
            <div className="space-y-4">
              {availableGuidelines.map((guideline) => {
                return (
                  <div
                    key={guideline.guideline_id}
                    className="flex items-start space-x-3 p-3 rounded-lg border hover:bg-accent/50 transition-colors"
                  >
                    <Checkbox
                      id={guideline.guideline_id}
                      checked={selectedGuidelines.has(guideline.guideline_id)}
                      onCheckedChange={() => handleGuidelineToggle(guideline.guideline_id)}
                    />
                    
                    <div className="flex-1">
                      <label
                        htmlFor={guideline.guideline_id}
                        className="font-medium cursor-pointer"
                      >
                        {guideline.name}
                      </label>
                      <p className="text-sm text-muted-foreground mt-1 line-clamp-2">
                        {guideline.description}
                      </p>
                      
                      <div className="flex items-center gap-2 mt-2 flex-wrap">
                        {guideline.applicable_categories && guideline.applicable_categories.length > 0 && (
                          <>
                            {guideline.applicable_categories.slice(0, 3).map((category) => (
                              <Badge key={category} variant="secondary" className="text-xs">
                                {category}
                              </Badge>
                            ))}
                            {guideline.applicable_categories.length > 3 && (
                              <Badge variant="secondary" className="text-xs">
                                +{guideline.applicable_categories.length - 3}
                              </Badge>
                            )}
                          </>
                        )}
                        
                        {guideline.criteria && guideline.criteria.length > 0 && (
                          <span className="text-xs text-muted-foreground">
                            • {guideline.criteria.length} criteria
                          </span>
                        )}
                        
                        {guideline.created_at && (
                          <span className="text-xs text-muted-foreground">
                            • Created: {new Date(guideline.created_at).toLocaleDateString()}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </ScrollArea>
        )}

        <DialogFooter>
          <Button variant="outline" onClick={handleCancel}>
            Cancel
          </Button>
          <Button
            onClick={handleSubmit}
            disabled={selectedGuidelines.size === 0 || isSubmitting}
          >
            {isSubmitting ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Adding...
              </>
            ) : (
              `Add ${selectedGuidelines.size} Guideline${selectedGuidelines.size !== 1 ? 's' : ''}`
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}