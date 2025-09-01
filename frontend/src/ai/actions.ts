'use server';

// This file contains the server-side actions that can be called from client components.

import {generateImageFromTextPrompt as _generateImageFromTextPrompt} from './flows/generate-image-from-text-prompt';
import {refineGeneratedImage as _refineGeneratedImage} from './flows/refine-generated-image';
import {
  generateVideoFromTextPrompt as _generateVideoFromTextPrompt,
  checkVideoGenerationStatus as _checkVideoGenerationStatus,
} from './flows/generate-video-from-text-prompt';

export const generateImageFromTextPrompt = _generateImageFromTextPrompt;
export const refineGeneratedImage = _refineGeneratedImage;
export const generateVideoFromTextPrompt = _generateVideoFromTextPrompt;
export const checkVideoGenerationStatus = _checkVideoGenerationStatus;
