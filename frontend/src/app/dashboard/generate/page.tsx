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

import {useState, useEffect} from 'react';
import {Button} from '@/components/ui/button';
import {Card, CardContent, CardHeader} from '@/components/ui/card';
import {Textarea} from '@/components/ui/textarea';
import {Label} from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import Image from 'next/image';
import {Sparkles, Wand2, Plus, CornerDownLeft, Palette, Video, FileText, Upload, X, FolderOpen} from 'lucide-react';
import {Input} from '@/components/ui/input';
import {Tabs, TabsList, TabsTrigger} from '@/components/ui/tabs';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '@/components/ui/dialog';
import {useToast} from '@/hooks/use-toast';
import {usePolling} from '@/hooks/use-polling';
import type {
  Guideline,
  ImageGenerationRequest,
  AspectRatio,
  ImageResolution,
  PersonGeneration,
  SafetyFilterLevel,
} from '@/lib/types';
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';
import {Accordion, AccordionContent, AccordionItem, AccordionTrigger} from '@/components/ui/accordion';
import {Switch} from '@/components/ui/switch';
import {videoAPI, VideoGenerationRequest} from '@/lib/api/video';
import {generationAPI} from '@/lib/api/generation';
import {assetsAPI} from '@/lib/api/assets';
import { guidelinesAPI } from '@/lib/api/guidelines';
import { campaignsAPI } from '@/lib/api/campaigns';
import type { Campaign } from '@/lib/types';
import { AssetSelector } from '@/components/AssetSelector';
import { AssetGroup } from '@/lib/types';


export default function GeneratePage() {
  const [generationType, setGenerationType] = useState<'image' | 'video' >(
    'image'
  );
  const [prompt, setPrompt] = useState('');
  const [aspectRatio, setAspectRatio] = useState('16:9');
  const [videoDuration, setVideoDuration] = useState(8);
  const [videoResolution, setVideoResolution] = useState('1080p');
  const [generatedImage, setGeneratedImage] = useState<string | null>(null);
  const [imageGcsUri, setImageGcsUri] = useState<string | null>(null);
  const [imageThumbnailUri, setImageThumbnailUri] = useState<string | null>(null);
  const [previousImage, setPreviousImage] = useState<{
    image: string;
    gcsUri: string | null;
    thumbnailUri: string | null;
    prompt: string;
  } | null>(null);
  const [selectedImage, setSelectedImage] = useState<'current' | 'previous'>('current');
  const [generatedVideo, setGeneratedVideo] = useState<string | null>(null);
  const [videoGcsUri, setVideoGcsUri] = useState<string | null>(null);
  const [videoThumbnailUri, setVideoThumbnailUri] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isPolling, setIsPolling] = useState(false);
  const [refinementPrompt, setRefinementPrompt] = useState('');
  const [allGuidelines, setAllGuidelines] = useState<Guideline[]>([]);
  const [selectedGuidelines, setSelectedGuidelines] = useState<Set<string>>(
    new Set()
  );
  const [inputImages, setInputImages] = useState<File[]>([]);
  const [startFrameFile, setStartFrameFile] = useState<File | null>(null);
  const [endFrameFile, setEndFrameFile] = useState<File | null>(null);
  const [isAddToAssetsModalOpen, setIsAddToAssetsModalOpen] = useState(false);
  const [isAssetSelectorOpen, setIsAssetSelectorOpen] = useState(false);
  const [assetSelectorMode, setAssetSelectorMode] = useState<'image' | 'startFrame' | 'endFrame'>('image');
  const {toast} = useToast();

  const [resolution, setResolution] = useState('1024');
  const [negativePrompt, setNegativePrompt] = useState('');
  const [numberOfImages, setNumberOfImages] = useState(1);
  const [guidanceScale, setGuidanceScale] = useState<number>(7.5);
  const [enhancePrompt, setEnhancePrompt] = useState(true);
  const [personGeneration, setPersonGeneration] = useState<PersonGeneration>(
    'ALLOW_ALL' as PersonGeneration
  );
  const [safetyFilterLevel, setSafetyFilterLevel] = useState<SafetyFilterLevel>(
    'BLOCK_SOME' as SafetyFilterLevel
  );
  const [language, setLanguage] = useState('en');
  const [outputCompressionQuality, setOutputCompressionQuality] = useState< 
    number | undefined 
  >(90);

  const [includeAudio, setIncludeAudio] = useState(true);

  useEffect(() => {
    const fetchGuidelines = async () => {
      try {
        const guidelines = await guidelinesAPI.listGuidelines();
        setAllGuidelines(guidelines);
      } catch (error) {
        console.error("Failed to fetch guidelines:", error);
        toast({
          variant: "destructive",
          title: "Error",
          description: "Failed to load brand guidelines.",
        });
      }
    };

    fetchGuidelines();
  }, []);

  // Check for asset data from sessionStorage when component mounts
  useEffect(() => {
    // Check for refine asset data
    const refineAssetData = sessionStorage.getItem('refineAsset');
    if (refineAssetData) {
      try {
        const asset = JSON.parse(refineAssetData);
        sessionStorage.removeItem('refineAsset');
        
        // Set to image tab
        setGenerationType('image');
        
        // Load the image from the URL
        fetch(asset.url)
          .then(res => res.blob())
          .then(blob => {
            const file = new File([blob], asset.name, { type: blob.type });
            setInputImages([file]);
            setPrompt(`Refine this image of ${asset.name}`);
          });
      } catch (error) {
        console.error('Error loading refine asset data:', error);
      }
    }
    
    // Check for video frame data
    const videoFrameData = sessionStorage.getItem('videoFrameAsset');
    if (videoFrameData) {
      try {
        const asset = JSON.parse(videoFrameData);
        sessionStorage.removeItem('videoFrameAsset');
        
        // Set to video tab
        setGenerationType('video');
        
        // Load the image from the URL
        fetch(asset.url)
          .then(res => {
            if (!res.ok) throw new Error('Failed to fetch asset');
            return res.blob();
          })
          .then(blob => {
            const file = new File([blob], asset.name, { type: blob.type || 'image/jpeg' });
            
            if (asset.frameType === 'start') {
              setStartFrameFile(file);
              setPrompt(`Create a video starting with ${asset.name}`);
            } else if (asset.frameType === 'end') {
              setEndFrameFile(file);
              setPrompt(`Create a video ending with ${asset.name}`);
            }
          })
          .catch(error => {
            console.error('Error fetching asset:', error);
            toast({
              variant: 'destructive',
              title: 'Error',
              description: 'Failed to load the selected asset. Please try selecting it again.',
            });
          });
      } catch (error) {
        console.error('Error loading video frame data:', error);
      }
    }
  }, []);

  const {startPolling, stopPolling} = usePolling(
    async (operationName: string) => {
      try {
        const status = await videoAPI.checkVideoStatus(operationName);

        if (status.done) {
          stopPolling();
          setIsLoading(false);
          setIsPolling(false);
          if (status.error) {
            toast({
              variant: 'destructive',
              title: 'Video Generation Failed',
              description: status.error,
            });
          } else if (status.videoUris && status.videoUris.length > 0) {
            const videoUri = status.videoUris[0];
            
            // Store GCS URI if available in metadata
            if (status.metadata?.gcs_uris && status.metadata.gcs_uris.length > 0) {
              setVideoGcsUri(status.metadata.gcs_uris[0]);
            }
            
            // Store thumbnail URI if available
            if (status.metadata?.thumbnail_uris && status.metadata.thumbnail_uris.length > 0) {
              setVideoThumbnailUri(status.metadata.thumbnail_uris[0]);
            }
            
            // Handle base64 data URLs or regular URLs
            if (videoUri.startsWith('data:')) {
              // Already a data URL, use as-is
              setGeneratedVideo(videoUri);
            } else if (videoUri.startsWith('http')) {
              // Full URL, use as-is
              setGeneratedVideo(videoUri);
            } else {
              // Relative URL, prepend API URL
              const API_URL = 
                process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
              setGeneratedVideo(`${API_URL}${videoUri}`);
            }
          }
        }
      } catch (error) {
        stopPolling();
        setIsLoading(false);
        setIsPolling(false);
        toast({
          variant: 'destructive',
          title: 'Error',
          description: 'Failed to check video status.',
        });
      }
    }
  );

  const handleGuidelineToggle = (guidelineId: string) => {
    setSelectedGuidelines(prev => {
      const newSet = new Set(prev);
      if (newSet.has(guidelineId)) {
        newSet.delete(guidelineId);
      } else {
        newSet.add(guidelineId);
      }
      return newSet;
    });
  };

  const getCombinedPrompt = () => {
    if (selectedGuidelines.size === 0) {
      return prompt;
    }
    const selected = allGuidelines.filter(g =>
      selectedGuidelines.has(g.guideline_id)
    );
    const guidelinesText = selected
      .map(g => `GUIDELINE: ${g.name}\nCONTENT: ${g.description}`)
      .join('\n\n');
    return `Using the following brand guidelines, please generate a creation based on the user's prompt.\n\n${guidelinesText}\n\nPROMPT: ${prompt}`;
  };

  const convertImageToBase64 = (file: File): Promise<string> => {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () =>
        resolve((reader.result as string).split(',')[1]); // remove base64 prefix
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
  };

  const handleGenerate = async () => {
    if (!prompt) return;
    setIsLoading(true);
    setGeneratedImage(null);
    setImageGcsUri(null);
    setImageThumbnailUri(null);
    setGeneratedVideo(null);
    setVideoGcsUri(null);
    setVideoThumbnailUri(null);

    try {
      if (generationType === 'image') {
        const mapAspectRatio = (ratio: string): AspectRatio | undefined => {
          switch (ratio) {
            case '1:1':
              return 'SQUARE' as AspectRatio;
            case '9:16':
              return 'VERTICAL' as AspectRatio;
            case '16:9':
              return 'HORIZONTAL' as AspectRatio;
            default:
              return undefined;
          }
        };

        const mapResolution = (res: string): ImageResolution | undefined => {
          switch (res) {
            case '1024':
              return 'RESOLUTION_1K' as ImageResolution;
            case '2048':
              return 'RESOLUTION_2K' as ImageResolution;
            default:
              return undefined;
          }
        };

        const request: ImageGenerationRequest = {
          prompt: prompt,
          images: inputImages.length > 0 ? inputImages : undefined,
          guideline_ids: Array.from(selectedGuidelines),
          aspect_ratio: mapAspectRatio(aspectRatio),
          resolution: mapResolution(resolution),
          number_of_images: 
            inputImages.length > 0 ? inputImages.length : numberOfImages,
          negative_prompt: negativePrompt,
          guidance_scale: guidanceScale,
          enhance_prompt: enhancePrompt,
          person_generation: personGeneration,
          safety_filter_level: safetyFilterLevel,
          language: language,
          output_compression_quality: outputCompressionQuality,
        };

        const result = await generationAPI.generateImage(request);
        console.log('Image generation result:', result);

        // Store GCS URI and thumbnail URI if available
        if (result.gcs_uris && result.gcs_uris.length > 0) {
          setImageGcsUri(result.gcs_uris[0]);
          console.log('Image GCS URI:', result.gcs_uris[0]);
        }
        if (result.thumbnail_uris && result.thumbnail_uris.length > 0) {
          setImageThumbnailUri(result.thumbnail_uris[0]);
          console.log('Image Thumbnail URI:', result.thumbnail_uris[0]);
        }

        if (result.images && result.images.length > 0) {
          const imageObj = result.images[0];
          console.log('First image object:', imageObj);

          let imageDataStr: string;

          // Handle different possible formats from backend
          if (typeof imageObj === 'string') {
            // Already a string (base64 or data URL)
            imageDataStr = imageObj;
          } else if (imageObj && typeof imageObj === 'object') {
            // Type assertion for the image object
            const imgObj = imageObj as any;
            
            // Check if it's an empty object (which might happen if image generation failed)
            if (Object.keys(imgObj).length === 0) {
              console.warn('Received empty image object, likely generation failed');
              throw new Error('Image generation failed - no image data received');
            }
            
            // It's an object - likely the serialized Image from google.genai.types
            // Check for various possible property names
            if (imgObj.imageBytes) {
              imageDataStr = imgObj.imageBytes;
            } else if (imgObj.image_bytes) {
              imageDataStr = imgObj.image_bytes;
            } else if (imgObj.data) {
              imageDataStr = imgObj.data;
            } else if (imgObj.base64) {
              imageDataStr = imgObj.base64;
            } else if (imgObj.image) {
              imageDataStr = imgObj.image;
            } else {
              console.error('Unknown image object structure:', imgObj);
              console.error('Available keys:', Object.keys(imgObj));
              throw new Error('Unexpected image format from server');
            }
          } else {
            console.error('Invalid image data type:', typeof imageObj, imageObj);
            throw new Error('Invalid image data received');
          }

          // Convert to data URL if needed
          if (imageDataStr && !imageDataStr.startsWith('data:')) {
            // The imageBytes field contains base64-encoded image data
            const imgObj = typeof imageObj === 'object' ? imageObj as any : {};
            const mimeType = imgObj.mimeType || imgObj.mime_type || request.output_format || 'image/png';
            
            // Clean up the base64 string if needed (remove any whitespace/newlines)
            const cleanBase64 = imageDataStr.replace(/[\s\n\r]/g, '');

            const dataUrl = `data:${mimeType};base64,${cleanBase64}`;
            console.log('Setting data URL with mime type:', mimeType);
            console.log('Data URL length:', dataUrl.length);
            console.log(
              'First 100 chars of data URL:',
              dataUrl.substring(0, 100)
            );

            setGeneratedImage(dataUrl);
            setSelectedImage('current');
          } else {
            setGeneratedImage(imageDataStr);
            setSelectedImage('current');
          }
        }
      } else {
        setIsPolling(true);
        const fullPrompt = getCombinedPrompt();
        const generateParams: VideoGenerationRequest = {
          prompt: fullPrompt,
          negativePrompt: negativePrompt || undefined,
          aspectRatio,
          durationSeconds: videoDuration,
          resolution: videoResolution,
          includeAudio,
        };

        if (startFrameFile) {
          generateParams.startFrame = await convertImageToBase64(startFrameFile);
        }
        if (endFrameFile) {
          generateParams.endFrame = await convertImageToBase64(endFrameFile);
        }

        const result = await videoAPI.generateVideo(generateParams);
        if (result.operationId) {
          startPolling(result.operationId);
        }
      }
    } catch (error: any) {
      toast({
        variant: 'destructive',
        title: 'Generation Failed',
        description: error.message,
      });
    } finally {
      if (generationType === 'image') {
        setIsLoading(false);
      }
    }
  };

  const handleRefine = async () => {
    if (!refinementPrompt) return;
    
    // Get the image to refine (current or previous based on selection)
    const imageToRefine = selectedImage === 'current' ? generatedImage : previousImage?.image;
    if (!imageToRefine) return;
    
    setIsLoading(true);
    try {
      // Get selected guidelines
      const guidelineIds = Array.from(selectedGuidelines);
      
      const result = await generationAPI.refineImage({
        imageUri: imageToRefine,
        prompt: refinementPrompt,
        aspect_ratio: aspectRatio,
        guideline_ids: guidelineIds.length > 0 ? guidelineIds : undefined,
      });

      // Handle the response the same way as generateImage
      console.log('Refine result:', result);
      
      // Store GCS URIs and thumbnails if available
      if (result.gcs_uris && result.gcs_uris.length > 0) {
        setImageGcsUri(result.gcs_uris[0]);
        console.log('Refined Image GCS URI:', result.gcs_uris[0]);
      }
      if (result.thumbnail_uris && result.thumbnail_uris.length > 0) {
        setImageThumbnailUri(result.thumbnail_uris[0]);
        console.log('Refined Image Thumbnail URI:', result.thumbnail_uris[0]);
      }

      if (result.images && result.images.length > 0) {
        const firstImage = result.images[0];
        let imageUrl: string;
        
        // Check the structure of the image object
        console.log('Refined image object structure:', Object.keys(firstImage));
        
        if (typeof firstImage === 'string') {
          // If it's already a base64 string
          imageUrl = firstImage.startsWith('data:') ? firstImage : `data:image/png;base64,${firstImage}`;
        } else if ((firstImage as any).image_bytes) {
          // If it has image_bytes property
          const mimeType = (firstImage as any).mime_type || 'image/png';
          imageUrl = `data:${mimeType};base64,${(firstImage as any).image_bytes}`;
        } else {
          console.error('Unknown refined image object structure:', firstImage);
          throw new Error('Invalid image format in response');
        }
        
        // Save current image as previous before setting new refined image
        if (generatedImage) {
          setPreviousImage({
            image: generatedImage,
            gcsUri: imageGcsUri,
            thumbnailUri: imageThumbnailUri,
            prompt: prompt
          });
        }
        
        setGeneratedImage(imageUrl);
        setSelectedImage('current');
        setRefinementPrompt('');
        
        toast({
          title: 'Success',
          description: 'Image refined successfully',
        });
      } else {
        throw new Error('No images in refinement response');
      }
    } catch (error: any) {
      toast({
        variant: 'destructive',
        title: 'Refinement Failed',
        description: error.message,
      });
    } finally {
      setIsLoading(false);
    }
  };


  const handleStartOver = () => {
    setGeneratedImage(null);
    setImageGcsUri(null);
    setImageThumbnailUri(null);
    setPreviousImage(null);
    setSelectedImage('current');
    setGeneratedVideo(null);
    setVideoGcsUri(null);
    setVideoThumbnailUri(null);
    setPrompt('');
    setRefinementPrompt('');
    setInputImages([]);
    setStartFrameFile(null);
    setEndFrameFile(null);
    stopPolling();
  };

  const handleImageUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    const maxImages = 4;

    if (files.length + inputImages.length > maxImages) {
      toast({
        variant: 'destructive',
        title: 'Too many images',
        description: `You can upload up to ${maxImages} images for image generation.`,
      });
      return;
    }

    const validFiles = files.filter(file => file.type.startsWith('image/'));
    if (validFiles.length !== files.length) {
      toast({
        variant: 'destructive',
        title: 'Invalid file type',
        description: 'Please upload only image files.',
      });
    }

    setInputImages(prev => [...prev, ...validFiles]);
  };

  const removeImage = (index: number) => {
    setInputImages(prev => prev.filter((_, i) => i !== index));
  };

  const handleFrameUpload = (
    e: React.ChangeEvent<HTMLInputElement>,
    frameType: 'start' | 'end'
  ) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!file.type.startsWith('image/')) {
      toast({
        variant: 'destructive',
        title: 'Invalid file type',
        description: 'Please upload only image files.',
      });
      return;
    }

    if (frameType === 'start') {
      setStartFrameFile(file);
    } else {
      setEndFrameFile(file);
    }
  };

  const removeFrame = (frameType: 'start' | 'end') => {
    if (frameType === 'start') {
      setStartFrameFile(null);
    } else {
      setEndFrameFile(null);
    }
  };

  const handleAssetSelect = async (asset: AssetGroup) => {
    // Close the modal immediately to prevent freezing
    setIsAssetSelectorOpen(false);
    
    try {
      // Fetch the asset image and convert to File
      if (asset.active_version?.url) {
        const response = await fetch(asset.active_version.url);
        if (!response.ok) {
          throw new Error(`Failed to fetch asset: ${response.statusText}`);
        }
        const blob = await response.blob();
        const file = new File([blob], asset.name, { type: blob.type || 'image/jpeg' });
        
        if (assetSelectorMode === 'image') {
          // For image generation, add to input images
          setInputImages(prev => [...prev, file]);
        } else if (assetSelectorMode === 'startFrame') {
          // For video start frame
          setStartFrameFile(file);
        } else if (assetSelectorMode === 'endFrame') {
          // For video end frame
          setEndFrameFile(file);
        }
        
        toast({
          title: 'Asset Selected',
          description: `"${asset.name}" has been added`,
        });
      }
    } catch (error) {
      console.error('Error loading asset:', error);
      // If there's an error, clear the selection
      if (assetSelectorMode === 'startFrame') {
        setStartFrameFile(null);
      } else if (assetSelectorMode === 'endFrame') {
        setEndFrameFile(null);
      }
      
      toast({
        variant: 'destructive',
        title: 'Error',
        description: error instanceof Error ? error.message : 'Failed to load the selected asset',
      });
    }
  };

  const currentResult =
    generationType === 'image' ? generatedImage : generatedVideo;
  const showRefine = generationType === 'image' && currentResult;

  // @ts-ignore
  // @ts-ignore
  return (
    <>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 items-start">
        <div className="space-y-6">
          <div>
            <h1 className="text-3xl font-bold font-headline tracking-tight">
              AI Content Generation
            </h1>
            <p className="text-muted-foreground">
              Create stunning, on-brand visuals from a simple text and image
              prompt.
            </p>
          </div>
          <Card>
            <CardHeader>
              <Tabs
                value={generationType}
                onValueChange={value =>
                  setGenerationType(value as 'image' | 'video')
                }
                className="w-full"
              >
                <TabsList className="grid w-full grid-cols-2">
                  <TabsTrigger value="image">
                    <Palette className="mr-2 h-4 w-4" />
                    Image
                  </TabsTrigger>
                  <TabsTrigger value="video">
                    <Video className="mr-2 h-4 w-4" />
                    Video
                  </TabsTrigger>
                </TabsList>
              </Tabs>
            </CardHeader>
            <CardContent className="p-6 pt-2 space-y-4">
              <div className="space-y-2">
                <Label htmlFor="prompt">Your Prompt</Label>
                <Textarea
                  id="prompt"
                  placeholder="e.g., A minimalist product shot of a blue bottle on a white background, with a single water droplet."
                  className="min-h-[120px]"
                  value={prompt}
                  onChange={e => setPrompt(e.target.value)}
                />
              </div>

              <div className="space-y-2">
                <Label>Brand Guidelines (Optional)</Label>
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <Button
                      variant="outline"
                      className="w-full justify-start font-normal"
                    >
                      <FileText className="mr-2 h-4 w-4" />
                      {selectedGuidelines.size > 0
                        ? `${selectedGuidelines.size} guidelines selected`
                        : 'Select guidelines...'}
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent className="w-[--radix-dropdown-menu-trigger-width]">
                    <DropdownMenuLabel>Apply Guidelines</DropdownMenuLabel>
                    <DropdownMenuSeparator />
                    {allGuidelines.map(g => (
                      <DropdownMenuCheckboxItem
                        key={g.guideline_id}
                        checked={selectedGuidelines.has(g.guideline_id)}
                        onCheckedChange={() =>
                          handleGuidelineToggle(g.guideline_id)
                        }
                      >
                        {g.name}
                      </DropdownMenuCheckboxItem>
                    ))}
                  </DropdownMenuContent>
                </DropdownMenu>
              </div>

              {generationType === 'image' && (
                <div className="space-y-2">
                  <Label>Reference Images (Optional)</Label>
                  <div className="text-sm text-muted-foreground mb-2">
                    Upload up to 4 reference images to guide the generation
                  </div>

                  {inputImages.length < 4 && (
                    <div className="flex gap-2">
                      <div className="flex-1 border-2 border-dashed border-border rounded-lg p-4 text-center hover:border-primary/50 transition-colors">
                        <Upload className="mx-auto h-6 w-6 text-muted-foreground mb-1" />
                        <label
                          htmlFor="image-upload"
                          className="cursor-pointer"
                        >
                          <span className="text-sm font-medium text-primary hover:text-primary/80">
                            Upload Image
                          </span>
                          <p className="text-xs text-muted-foreground mt-1">
                            PNG, JPG up to 10MB
                          </p>
                          <input
                            id="image-upload"
                            type="file"
                            multiple
                            accept="image/*"
                            className="sr-only"
                            onChange={handleImageUpload}
                          />
                        </label>
                      </div>
                      <div className="flex-1">
                        <Button
                          variant="outline"
                          className="w-full h-full"
                          onClick={() => {
                            setAssetSelectorMode('image');
                            setIsAssetSelectorOpen(true);
                          }}
                        >
                          <FolderOpen className="mr-2 h-4 w-4" />
                          Select from Assets
                        </Button>
                      </div>
                    </div>
                  )}

                  {inputImages.length > 0 && (
                    <div className="grid grid-cols-2 gap-2">
                      {inputImages.map((file, index) => (
                        <div key={index} className="relative group">
                          <div className="aspect-square rounded-lg overflow-hidden bg-muted">
                            <img
                              src={URL.createObjectURL(file)}
                              alt={`Input ${index + 1}`}
                              className="w-full h-full object-cover"
                            />
                          </div>
                          <button
                            onClick={() => removeImage(index)}
                            className="absolute -top-2 -right-2 bg-destructive text-destructive-foreground rounded-full p-1 opacity-0 group-hover:opacity-100 transition-opacity"
                          >
                            <X className="h-3 w-3" />
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {generationType === 'video' && (
                <div className="space-y-4">
                  <div>
                    <Label>Frame Images (Optional)</Label>
                    <p className="text-sm text-muted-foreground">
                      Upload a start and/or end frame for the video.
                    </p>
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <Label htmlFor="start-frame-upload">Start Frame</Label>
                      {startFrameFile ? (
                        <div className="relative group">
                          <div className="aspect-square rounded-lg overflow-hidden bg-muted">
                            <img
                              src={URL.createObjectURL(startFrameFile)}
                              alt="Start frame"
                              className="w-full h-full object-cover"
                            />
                          </div>
                          <button
                            onClick={() => removeFrame('start')}
                            className="absolute -top-2 -right-2 bg-destructive text-destructive-foreground rounded-full p-1 opacity-0 group-hover:opacity-100 transition-opacity"
                          >
                            <X className="h-3 w-3" />
                          </button>
                        </div>
                      ) : (
                        <div className="space-y-2">
                          <div className="border-2 border-dashed border-border rounded-lg p-4 text-center hover:border-primary/50 transition-colors">
                            <Upload className="mx-auto h-6 w-6 text-muted-foreground mb-1" />
                            <label
                              htmlFor="start-frame-upload"
                              className="cursor-pointer"
                            >
                              <span className="text-sm font-medium text-primary hover:text-primary/80">
                                Upload Image
                              </span>
                              <input
                                id="start-frame-upload"
                                type="file"
                                accept="image/*"
                                className="sr-only"
                                onChange={e => handleFrameUpload(e, 'start')}
                              />
                            </label>
                          </div>
                          <Button
                            variant="outline"
                            className="w-full"
                            size="sm"
                            onClick={() => {
                              setAssetSelectorMode('startFrame');
                              setIsAssetSelectorOpen(true);
                            }}
                          >
                            <FolderOpen className="mr-2 h-3 w-3" />
                            Select from Assets
                          </Button>
                        </div>
                      )}
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="end-frame-upload">End Frame</Label>
                      {endFrameFile ? (
                        <div className="relative group">
                          <div className="aspect-square rounded-lg overflow-hidden bg-muted">
                            <img
                              src={URL.createObjectURL(endFrameFile)}
                              alt="End frame"
                              className="w-full h-full object-cover"
                            />
                          </div>
                          <button
                            onClick={() => removeFrame('end')}
                            className="absolute -top-2 -right-2 bg-destructive text-destructive-foreground rounded-full p-1 opacity-0 group-hover:opacity-100 transition-opacity"
                          >
                            <X className="h-3 w-3" />
                          </button>
                        </div>
                      ) : (
                        <div className="space-y-2">
                          <div className="border-2 border-dashed border-border rounded-lg p-4 text-center hover:border-primary/50 transition-colors">
                            <Upload className="mx-auto h-6 w-6 text-muted-foreground mb-1" />
                            <label
                              htmlFor="end-frame-upload"
                              className="cursor-pointer"
                            >
                              <span className="text-sm font-medium text-primary hover:text-primary/80">
                                Upload Image
                              </span>
                              <input
                                id="end-frame-upload"
                                type="file"
                                accept="image/*"
                                className="sr-only"
                                onChange={e => handleFrameUpload(e, 'end')}
                              />
                            </label>
                          </div>
                          <Button
                            variant="outline"
                            className="w-full"
                            size="sm"
                            onClick={() => {
                              setAssetSelectorMode('endFrame');
                              setIsAssetSelectorOpen(true);
                            }}
                          >
                            <FolderOpen className="mr-2 h-3 w-3" />
                            Select from Assets
                          </Button>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              )}

              {inputImages.length === 0 && (
                <div className="grid grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <Label>Aspect Ratio</Label>
                    <Select value={aspectRatio} onValueChange={setAspectRatio}>
                      <SelectTrigger>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {generationType === 'image' ? (
                          <>
                            <SelectItem value="1:1">1:1 (Square)</SelectItem>
                            <SelectItem value="16:9">
                              16:9 (Widescreen)
                            </SelectItem>
                            <SelectItem value="9:16">9:16 (Vertical)</SelectItem>
                            <SelectItem value="4:3">4:3 (Standard)</SelectItem>
                          </>
                        ) : (
                          <>
                            <SelectItem value="16:9">
                              16:9 (Widescreen)
                            </SelectItem>
                            <SelectItem value="9:16">9:16 (Vertical)</SelectItem>
                            <SelectItem value="1:1">
                              1:1 (Square - Converts to 16:9)
                            </SelectItem>
                            <SelectItem value="4:3">
                              4:3 (Standard - Converts to 16:9)
                            </SelectItem>
                          </>
                        )}
                      </SelectContent>
                    </Select>
                  </div>
                  {generationType === 'image' ? (
                    <div className="space-y-2">
                      <Label>Resolution</Label>
                      <Select value={resolution} onValueChange={setResolution}>
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="1024">1024x1024</SelectItem>
                          <SelectItem value="2048">2048x2048</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  ) : (
                    <>
                      <div className="space-y-2">
                        <Label>Resolution</Label>
                        <Select
                          value={videoResolution}
                          onValueChange={setVideoResolution}
                        >
                          <SelectTrigger>
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="720p">720p (HD)</SelectItem>
                            <SelectItem value="1080p">1080p (Full HD)</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                      <div className="space-y-2">
                        <Label>Duration</Label>
                        <Select
                          value={videoDuration.toString()}
                          onValueChange={value =>
                            setVideoDuration(parseInt(value))
                          }
                        >
                          <SelectTrigger>
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="5" disabled> 
                              5 Seconds (Coming Soon)
                            </SelectItem>
                            <SelectItem value="8">8 Seconds</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                    </>
                  )}
                </div>
              )}

            {(inputImages.length === 0 || generationType === 'video') && (
            <Accordion type="single" collapsible className="w-full">
                <AccordionItem value="advanced">
                  <AccordionTrigger>Advanced Settings</AccordionTrigger>
                  <AccordionContent className="space-y-4 pt-2">
                    <div className="space-y-2">
                      <Label htmlFor="negative-prompt">Negative Prompt</Label>
                      <Input
                        id="negative-prompt"
                        value={negativePrompt}
                        onChange={e => setNegativePrompt(e.target.value)}
                        placeholder={
                          generationType === 'image'
                            ? "e.g., blurry, ugly, text"
                            : "e.g., shaky camera, low quality, blurry"
                        }
                      />
                    </div>
                    
                    {generationType === 'image' && (
                      <>
                        <div className="grid grid-cols-2 gap-4">
                          <div className="space-y-2">
                            <Label htmlFor="num-images">
                              Number of Images
                            </Label>
                            <Input
                              id="num-images"
                              type="number"
                              value={numberOfImages}
                              onChange={e =>
                                setNumberOfImages(
                                  Math.max(1, parseInt(e.target.value))
                                )
                              }
                              min={1}
                              max={4}
                            />
                          </div>
                        </div>

                        <div className="space-y-2">
                          <Label htmlFor="guidance-scale">Guidance Scale</Label>
                          <Input
                            id="guidance-scale"
                            type="number"
                            value={guidanceScale}
                            onChange={e =>
                              setGuidanceScale(parseFloat(e.target.value))
                            }
                            step={0.5}
                          />
                        </div>
                        <div className="grid grid-cols-2 gap-4">
                          <div className="space-y-2">
                            <Label>Person Generation</Label>
                            <Select
                              value={personGeneration}
                              onValueChange={value =>
                                setPersonGeneration(value as PersonGeneration)
                              }
                            >
                              <SelectTrigger>
                                <SelectValue />
                              </SelectTrigger>
                              <SelectContent>
                                <SelectItem value="ALLOW_ALL">
                                  Allow All
                                </SelectItem>
                                <SelectItem value="BLOCK_ALL">
                                  Block All
                                </SelectItem>
                                <SelectItem value="BLOCK_NONE">
                                  Block None
                                </SelectItem>
                              </SelectContent>
                            </Select>
                          </div>
                          <div className="space-y-2">
                            <Label>Safety Filter Level</Label>
                            <Select
                              value={safetyFilterLevel}
                              onValueChange={value =>
                                setSafetyFilterLevel(
                                  value as SafetyFilterLevel
                                )
                              }
                            >
                              <SelectTrigger>
                                <SelectValue />
                              </SelectTrigger>
                              <SelectContent>
                                <SelectItem value="BLOCK_FEW">Block Few</SelectItem>
                                <SelectItem value="BLOCK_SOME">
                                  Block Some
                                </SelectItem>
                                <SelectItem value="BLOCK_ALL">Block All</SelectItem>
                              </SelectContent>
                            </Select>
                          </div>
                        </div>
                        <div className="grid grid-cols-2 gap-4">
                          <div className="space-y-2">
                            <Label htmlFor="language">Language</Label>
                            <Input
                              id="language"
                              value={language}
                              onChange={e => setLanguage(e.target.value)}
                              placeholder="e.g., en"
                            />
                          </div>
                          <div className="space-y-2">
                            <Label htmlFor="compression">
                              Output Compression Quality
                            </Label>
                            <Input
                              id="compression"
                              type="number"
                              value={outputCompressionQuality ?? ''}
                              onChange={e =>
                                setOutputCompressionQuality(
                                  e.target.value
                                    ? parseInt(e.target.value)
                                    : undefined
                                )
                              }
                              placeholder="1-100"
                            />
                          </div>
                        </div>
                        <div className="flex items-center justify-between rounded-lg border p-3">
                          <div className="space-y-0.5">
                            <Label>Enhance Prompt</Label>
                            <p className="text-sm text-muted-foreground">
                              Let the AI improve your prompt for better
                              results.
                            </p>
                          </div>
                          <Switch
                            checked={enhancePrompt}
                            onCheckedChange={setEnhancePrompt}
                          />
                        </div>
                      </>
                    )}

                    {generationType === 'video' && (
                      <>
                        <div className="flex items-center justify-between rounded-lg border p-3">
                          <div className="space-y-0.5">
                            <Label>Include Audio</Label>
                            <p className="text-sm text-muted-foreground">
                              Generate audio for the video.
                            </p>
                          </div>
                          <Switch
                            checked={includeAudio}
                            onCheckedChange={setIncludeAudio}
                          />
                        </div>
                      </>
                    )}
                  </AccordionContent>
                </AccordionItem>
              </Accordion>
              )}
              <Button
                size="lg"
                className="w-full"
                onClick={handleGenerate}
                disabled={isLoading || !prompt}
              >
                <Sparkles className="mr-2 h-5 w-5" />
                {isLoading
                  ? isPolling
                    ? 'Generating video...'
                    : 'Generating image...'
                  : `Generate ${generationType}`}
              </Button>
            </CardContent>
          </Card>
        </div>

        <div className="sticky top-24">
          <Card className="h-[70vh] flex flex-col overflow-hidden">
            <CardContent className="p-4 flex-1 flex flex-col items-center justify-center bg-muted/20 rounded-t-lg overflow-auto">
              {isLoading && (
                <div className="flex flex-col items-center gap-4 text-muted-foreground">
                  <Sparkles className="h-16 w-16 animate-pulse text-primary" />
                  <p className="font-semibold">
                    {isPolling
                      ? 'Processing video, this may take a minute...'
                      : 'Generating your masterpiece...'}
                  </p>
                </div>
              )}
              {!isLoading && generatedImage && generatedImage !== '' && (
                <div className="w-full h-full flex flex-col space-y-4">
                  {/* Image history selector - only show if we have a previous image */}
                  {previousImage && (
                    <div className="flex gap-2 p-2 bg-muted/50 rounded-lg">
                      <Button
                        variant={selectedImage === 'previous' ? 'default' : 'outline'}
                        size="sm"
                        onClick={() => setSelectedImage('previous')}
                        className="flex-1"
                      >
                        Previous
                      </Button>
                      <Button
                        variant={selectedImage === 'current' ? 'default' : 'outline'}
                        size="sm"
                        onClick={() => setSelectedImage('current')}
                        className="flex-1"
                      >
                        Current
                      </Button>
                    </div>
                  )}
                  
                  {/* Display selected image */}
                  <div className="relative flex-1 min-h-[400px] w-full">
                    <Image
                      src={selectedImage === 'current' ? generatedImage : (previousImage?.image || generatedImage)}
                      alt={selectedImage === 'current' ? prompt : (previousImage?.prompt || prompt)}
                      fill
                      sizes="(max-width: 768px) 100vw, 50vw"
                      className="object-contain rounded-md"
                      priority
                    />
                  </div>
                  
                  {/* Show which image is selected */}
                  {previousImage && (
                    <div className="text-center text-sm text-muted-foreground">
                      Viewing: {selectedImage === 'current' ? 'Current Generation' : 'Previous Generation'}
                    </div>
                  )}
                </div>
              )}
              {!isLoading && generatedVideo && (
                <div className="relative w-full h-full max-h-[50vh] flex items-center justify-center">
                  <video
                    src={generatedVideo}
                    controls
                    autoPlay
                    loop
                    className="max-w-full max-h-full object-contain rounded-md"
                    onError={e => {
                      const video = e.currentTarget as HTMLVideoElement;
                      console.error('Video playback error:', {
                        error: video.error,
                        errorCode: video.error?.code,
                        errorMessage: video.error?.message,
                        src: video.src,
                        readyState: video.readyState,
                        networkState: video.networkState,
                      });
                    }}
                    onLoadedData={() =>
                      console.log('Video loaded successfully:', generatedVideo)
                    }
                    onLoadStart={() =>
                      console.log('Video loading started:', generatedVideo)
                    }
                  />
                </div>
              )}
              {!isLoading && !currentResult && (
                <div className="text-center text-muted-foreground">
                  <Palette className="mx-auto h-16 w-16 mb-4" />
                  <p className="font-semibold">
                    Your generated content will appear here.
                  </p>
                </div>
              )}
            </CardContent>
            {currentResult && !isLoading && (
              <div className="border-t p-4 space-y-3 flex-shrink-0">
                {showRefine && (
                  <div className="flex gap-2">
                    <Input
                      placeholder="Refine with another prompt... (e.g., 'make it more vibrant')"
                      value={refinementPrompt}
                      onChange={e => setRefinementPrompt(e.target.value)}
                    />
                    <Button onClick={handleRefine} disabled={!refinementPrompt}>
                      <Wand2 className="h-4 w-4" />
                    </Button>
                  </div>
                )}
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    className="w-full"
                    onClick={handleStartOver}
                  >
                    <CornerDownLeft className="mr-2 h-4 w-4" /> Start Over
                  </Button>
                  <Button
                    className="w-full"
                    onClick={() => setIsAddToAssetsModalOpen(true)}
                  >
                    <Plus className="mr-2 h-4 w-4" /> 
                    {previousImage && selectedImage === 'previous' ? 'Add Previous to Assets' : 'Add to Assets'}
                  </Button>
                </div>
              </div>
            )}
          </Card>
        </div>
      </div>
      <AddToAssetsModal
        isOpen={isAddToAssetsModalOpen}
        onClose={() => setIsAddToAssetsModalOpen(false)}
        assetUrl={generationType === 'image' && selectedImage === 'previous' && previousImage 
          ? previousImage.image 
          : currentResult}
        assetType={generationType}
        gcsUri={generationType === 'video' 
          ? videoGcsUri 
          : (generationType === 'image' 
            ? (selectedImage === 'previous' && previousImage 
              ? previousImage.gcsUri 
              : imageGcsUri) 
            : null)}
        thumbnailUri={generationType === 'video' 
          ? videoThumbnailUri 
          : (generationType === 'image' 
            ? (selectedImage === 'previous' && previousImage 
              ? previousImage.thumbnailUri 
              : imageThumbnailUri) 
            : null)}
        prompt={selectedImage === 'previous' && previousImage 
          ? previousImage.prompt 
          : prompt}
        onSuccess={() => {
          setIsAddToAssetsModalOpen(false);
          // Success toast is shown in the modal's handleSubmit
        }}
      />

      <AssetSelector
        isOpen={isAssetSelectorOpen}
        onClose={() => setIsAssetSelectorOpen(false)}
        onSelect={handleAssetSelect}
        assetTypes={assetSelectorMode === 'image' ? ['IMAGE'] : ['IMAGE', 'VIDEO']}
        title={
          assetSelectorMode === 'image'
            ? 'Select Reference Image'
            : assetSelectorMode === 'startFrame'
            ? 'Select Start Frame'
            : 'Select End Frame'
        }
      />
    </>
  );
}

interface AddToAssetsModalProps {
  isOpen: boolean;
  onClose: () => void;
  assetUrl: string | null;
  assetType: 'image' | 'video';
  gcsUri?: string | null;
  thumbnailUri?: string | null;
  prompt: string;
  onSuccess: () => void;
}

function AddToAssetsModal({
  isOpen,
  onClose,
  assetUrl,
  assetType,
  gcsUri,
  thumbnailUri,
  prompt,
  onSuccess,
}: AddToAssetsModalProps) {
  const [name, setName] = useState('');
  const [category, setCategory] = useState<string>(assetType === 'video' ? 'VIDEO' : 'IMAGE');
  const [tags, setTags] = useState('');
  const [selectedCampaignId, setSelectedCampaignId] = useState<string | null>(null);
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [isLoadingCampaigns, setIsLoadingCampaigns] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const {toast} = useToast();

  useEffect(() => {
    if (isOpen && prompt) {
      const defaultName =
        prompt.length > 50 ? prompt.substring(0, 47) + '...' : prompt;
      setName(defaultName);
    }
  }, [isOpen, prompt]);

  useEffect(() => {
    const fetchCampaigns = async () => {
      if (!isOpen) return;
      
      setIsLoadingCampaigns(true);
      try {
        const campaignsList = await campaignsAPI.listCampaigns();
        setCampaigns(campaignsList);
      } catch (error) {
        console.error('Failed to fetch campaigns:', error);
        toast({
          variant: 'destructive',
          title: 'Error',
          description: 'Failed to load campaigns.',
        });
      } finally {
        setIsLoadingCampaigns(false);
      }
    };

    fetchCampaigns();
  }, [isOpen, toast]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name || !category || !assetUrl) {
      toast({
        variant: 'destructive',
        title: 'Missing Fields',
        description: 'Please provide a name and category.',
      });
      return;
    }

    setIsSaving(true);
    try {
      let gcsPath;
      
      // If we have a GCS URI directly (for videos), use it
      if (gcsUri) {
        gcsPath = gcsUri;
      } else {
        // For images or fallback, try to parse the URL
        const url = new URL(assetUrl);
        const pathParts = url.pathname.split('/');
        // Find the bucket name in the path
        const bucketIndex = pathParts.findIndex(part => part.endsWith('-assets'));
        if (bucketIndex === -1) {
          throw new Error('Could not determine GCS bucket from URL');
        }
        const bucketName = pathParts[bucketIndex];
        const objectPath = pathParts.slice(bucketIndex + 1).join('/');
        gcsPath = `gs://${bucketName}/${objectPath}`;
      }

      // Parse tags from comma-separated string
      const tagsList = tags
        .split(',')
        .map(tag => tag.trim())
        .filter(tag => tag.length > 0);

      // Create the asset
      const createdAsset = await assetsAPI.createAssetFromGCS({
        name,
        category,
        prompt,
        gcs_path: gcsPath,
        thumbnail_gcs_path: thumbnailUri || undefined,
        tags: tagsList,
      });

      // If a campaign is selected, add the asset to it
      let campaignName: string | null = null;
      if (selectedCampaignId && createdAsset.id) {
        try {
          const campaign = campaigns.find(c => c.campaign_id === selectedCampaignId);
          if (campaign) {
            campaignName = campaign.name;
            // Add the new asset ID to the campaign's asset_ids
            const updatedAssetIds = [...(campaign.asset_ids || []), createdAsset.id];
            await campaignsAPI.updateCampaign(selectedCampaignId, {
              asset_ids: updatedAssetIds,
            });
          }
        } catch (error: any) {
          // Asset was created but failed to add to campaign
          toast({
            variant: 'destructive',
            title: 'Partial Success',
            description: `Asset saved but failed to add to campaign: ${error.message}`,
          });
          onSuccess();
          return;
        }
      }

      // Show success message
      toast({
        title: 'Success',
        description: campaignName 
          ? `Asset saved and added to campaign "${campaignName}".`
          : 'Asset saved successfully.',
      });

      onSuccess();
    } catch (error: any) {
      toast({variant: 'destructive', title: 'Save Failed', description: error.message});
    } finally {
      setIsSaving(false);
    }
  };

  const handleClose = () => {
    setSelectedCampaignId(null);
    setName('');
    setCategory('');
    setTags('');
    onClose();
  };

  return (
    <Dialog open={isOpen} onOpenChange={handleClose}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Add to Assets</DialogTitle>
          <DialogDescription>
            Save your generated content to your asset library.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="asset-name">Asset Name</Label>
            <Input
              id="asset-name"
              value={name}
              onChange={e => setName(e.target.value)}
              placeholder="e.g., 'Summer Campaign Video'"
              required
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="asset-category">Category</Label>
            <Select value={category} onValueChange={setCategory}>
              <SelectTrigger id="asset-category">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="IMAGE">Image</SelectItem>
                <SelectItem value="VIDEO">Video</SelectItem>
                <SelectItem value="LINKEDIN_POST">LinkedIn Post</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="asset-tags">Tags</Label>
            <Input
              id="asset-tags"
              value={tags}
              onChange={e => setTags(e.target.value)}
              placeholder="e.g., summer, campaign, product-launch (comma-separated)"
            />
            <p className="text-xs text-muted-foreground">
              Add comma-separated tags to help organize and find this asset later
            </p>
          </div>
          <div className="space-y-2">
            <Label htmlFor="campaign-select">Add to Campaign (Optional)</Label>
            <Select 
              value={selectedCampaignId || 'none'} 
              onValueChange={(value) => setSelectedCampaignId(value === 'none' ? null : value)}
            >
              <SelectTrigger id="campaign-select" disabled={isLoadingCampaigns}>
                <SelectValue placeholder={isLoadingCampaigns ? "Loading campaigns..." : "Select a campaign..."} />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="none">None</SelectItem>
                {campaigns.map((campaign) => (
                  <SelectItem key={campaign.campaign_id} value={campaign.campaign_id}>
                    {campaign.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <p className="text-sm text-muted-foreground">
              Optionally assign this asset to an existing campaign
            </p>
          </div>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={handleClose}
              disabled={isSaving}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={isSaving}>
              {isSaving ? 'Saving...' : 'Save to Assets'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}