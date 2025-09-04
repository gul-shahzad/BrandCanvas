'use server';

// This file contains the server-side actions that can be called from client components.

import {generateImageFromTextPrompt as _generateImageFromTextPrompt} from './flows/generate-image-from-text-prompt';
import {
  generateVideoFromTextPrompt as _generateVideoFromTextPrompt,
  checkVideoGenerationStatus as _checkVideoGenerationStatus,
} from './flows/generate-video-from-text-prompt';

export const generateImageFromTextPrompt = _generateImageFromTextPrompt;
export const generateVideoFromTextPrompt = _generateVideoFromTextPrompt;
export const checkVideoGenerationStatus = _checkVideoGenerationStatus;
