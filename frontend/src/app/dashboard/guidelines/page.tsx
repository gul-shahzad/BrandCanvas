'use client';

import { useState } from 'react';
import type { Guideline } from '@/lib/types';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import { PlusCircle, Upload, Pencil } from 'lucide-react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogDescription } from '@/components/ui/dialog';
import { Textarea } from '@/components/ui/textarea';

const placeholderGuidelines: Guideline[] = [
  { id: '1', name: 'Primary Brand Guidelines', categories: ['core', 'marketing'], content: 'Our main colors are #4285F4 (blue) and #E3F2FD (light blue). Logo should always have 24px padding...', summary: 'Core color and logo usage rules.', keywords: ['color', 'logo', 'spacing'] },
  { id: '2', name: 'Social Media Kit', categories: ['social', 'linkedin', 'tiktok'], content: 'For TikTok videos, use upbeat music and fast cuts. For LinkedIn, maintain a professional tone.', summary: 'Guidelines for social media platforms.', keywords: ['tiktok', 'linkedin', 'tone', 'video'] }
];

export default function GuidelinesPage() {
  const [guidelines, setGuidelines] = useState<Guideline[]>(placeholderGuidelines);
  const [isUploadDialogOpen, setIsUploadDialogOpen] = useState(false);
  const [isRubricDialogOpen, setIsRubricDialogOpen] = useState(false);
  const [selectedGuideline, setSelectedGuideline] = useState<Guideline | null>(null);

  const handleUpload = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const formData = new FormData(e.currentTarget);
    const newGuideline: Guideline = {
      id: String(Date.now()),
      name: formData.get('name') as string || 'New Guideline',
      categories: (formData.get('categories') as string).split(',').map(c => c.trim()),
      content: 'Uploaded content would be here.',
      summary: 'AI-generated summary would appear here.',
      keywords: ['ai', 'generated', 'keywords'],
    };
    setGuidelines(prev => [...prev, newGuideline]);
    setIsUploadDialogOpen(false);
  };

  const handleRubricSave = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const formData = new FormData(e.currentTarget);
    const newContent = formData.get('rubricContent') as string;
    if (selectedGuideline) {
      setSelectedGuideline({ ...selectedGuideline, content: newContent });
      setGuidelines(guidelines.map(g => g.id === selectedGuideline.id ? { ...g, content: newContent } : g));
    }
    setIsRubricDialogOpen(false);
  };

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

      <div className="grid gap-6">
        {guidelines.map(guideline => (
          <Card key={guideline.id}>
            <CardHeader>
              <div className="flex justify-between items-start">
                <div>
                  <CardTitle>{guideline.name}</CardTitle>
                  <div className="flex flex-wrap gap-2 mt-2">
                    {guideline.categories.map(cat => <Badge key={cat} variant="outline">{cat}</Badge>)}
                  </div>
                </div>
                <Button variant="ghost" size="icon" onClick={() => { setSelectedGuideline(guideline); setIsRubricDialogOpen(true); }}>
                  <Pencil className="h-4 w-4" />
                  <span className="sr-only">Edit Rubric</span>
                </Button>
              </div>
            </CardHeader>
            <CardContent>
              <h4 className="font-semibold mb-1">AI Summary</h4>
              <p className="text-sm text-muted-foreground mb-3">{guideline.summary}</p>
              <h4 className="font-semibold mb-1">AI Keywords</h4>
              <div className="flex flex-wrap gap-2">
                {guideline.keywords.map(kw => <Badge key={kw} variant="secondary">{kw}</Badge>)}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      <Dialog open={isUploadDialogOpen} onOpenChange={setIsUploadDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="font-headline text-2xl">Upload New Guideline</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleUpload} className="space-y-4">
            <div>
              <label htmlFor="name" className="block text-sm font-medium mb-1">Guideline Name</label>
              <Input id="name" name="name" placeholder="e.g., Q4 Marketing Kit" required />
            </div>
            <div>
              <label htmlFor="categories" className="block text-sm font-medium mb-1">Categories (comma-separated)</label>
              <Input id="categories" name="categories" placeholder="e.g., social, linkedin" />
            </div>
            <div>
              <label htmlFor="file" className="block text-sm font-medium mb-1">Guideline File (PDF or Text)</label>
              <div className="mt-2 flex justify-center rounded-lg border border-dashed border-border px-6 py-10">
                <div className="text-center">
                  <Upload className="mx-auto h-12 w-12 text-muted-foreground" />
                  <div className="mt-4 flex text-sm leading-6 text-muted-foreground">
                    <label htmlFor="file-upload" className="relative cursor-pointer rounded-md font-semibold text-primary focus-within:outline-none focus-within:ring-2 focus-within:ring-primary focus-within:ring-offset-2 hover:text-primary/80">
                      <span>Upload a file</span>
                      <input id="file-upload" name="file" type="file" className="sr-only" />
                    </label>
                    <p className="pl-1">or drag and drop</p>
                  </div>
                  <p className="text-xs leading-5">PDF, TXT up to 10MB</p>
                </div>
              </div>
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setIsUploadDialogOpen(false)}>Cancel</Button>
              <Button type="submit">Process with AI</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {selectedGuideline && (
        <Dialog open={isRubricDialogOpen} onOpenChange={setIsRubricDialogOpen}>
          <DialogContent className="max-w-2xl">
            <DialogHeader>
              <DialogTitle className="font-headline text-2xl">Customize Alignment Rubric</DialogTitle>
              <DialogDescription>
                Edit the content used by the AI to score asset alignment for '{selectedGuideline.name}'.
              </DialogDescription>
            </DialogHeader>
            <form onSubmit={handleRubricSave}>
              <Textarea name="rubricContent" defaultValue={selectedGuideline.content} className="min-h-[400px] my-4" />
              <DialogFooter>
                <Button type="button" variant="outline" onClick={() => setIsRubricDialogOpen(false)}>Cancel</Button>
                <Button type="submit">Save Rubric</Button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>
      )}

    </div>
  );
}
