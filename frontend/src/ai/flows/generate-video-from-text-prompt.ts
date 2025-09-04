'use server';
/**
 * @fileOverview This file defines a Genkit flow for generating videos from text prompts.
 *
 * It uses the Veo model to create a video and polls for its completion.
 *
 * @exports {
 *   generateVideoFromTextPrompt,
 *   checkVideoGenerationStatus,
 *   GenerateVideoFromTextPromptInput,
 *   GenerateVideoFromTextPromptOutput,
 *   CheckVideoStatusInput,
 *   CheckVideoStatusOutput
 * }
 */

import {ai} from '@/ai/genkit';
import {z} from 'genkit';
import {VideoAPIClient} from '../../lib/api/video';

// Define the input schema for the generateVideoFromTextPrompt flow.
const GenerateVideoFromTextPromptInputSchema = z.object({
  prompt: z.string().describe('The text prompt to use to generate the video.'),
  negativePrompt: z.string().optional().describe('What to avoid in the generated video.'),
  durationSeconds: z.number().optional().describe('The duration of the video in seconds.'),
  aspectRatio: z.string().optional().describe('The aspect ratio of the video.'),
  resolution: z.string().optional().describe('The resolution of the video (720p or 1080p).'),
  startImage: z.string().optional().describe('Base64-encoded start frame image.'),
  endImage: z.string().optional().describe('Base64-encoded end frame image.'),
  includeAudio: z.boolean().optional().describe('Whether to include audio in the generated video.'),
  guidelineIds: z.array(z.string()).optional().describe('Brand guideline IDs to apply to the video.'),
  authToken: z.string().optional().describe('Firebase auth token for API authentication.'),
});

// Define the output schema for the generateVideoFromTextPrompt flow.
const GenerateVideoFromTextPromptOutputSchema = z.object({
  operationName: z.string().describe('The name of the long-running operation for video generation.'),
});

export type GenerateVideoFromTextPromptInput = z.infer<typeof GenerateVideoFromTextPromptInputSchema>;
export type GenerateVideoFromTextPromptOutput = z.infer<typeof GenerateVideoFromTextPromptOutputSchema>;

// Define the input schema for checking the video generation status.
const CheckVideoStatusInputSchema = z.object({
  operationName: z.string(),
  authToken: z.string().optional().describe('Firebase auth token for API authentication.'),
});

// Define the output schema for checking the video generation status.
const CheckVideoStatusOutputSchema = z.object({
  done: z.boolean(),
  videoUri: z.string().optional().describe('The URI of the generated video when done.'),
  error: z.string().optional().describe('Any error message that occurred.'),
});

export type CheckVideoStatusInput = z.infer<typeof CheckVideoStatusInputSchema>;
export type CheckVideoStatusOutput = z.infer<typeof CheckVideoStatusOutputSchema>;

/**
 * Initiates video generation from a text prompt.
 * @param input The prompt and configuration for video generation.
 * @returns The operation name to track the generation status.
 */
export async function generateVideoFromTextPrompt(
  input: GenerateVideoFromTextPromptInput
): Promise<GenerateVideoFromTextPromptOutput> {
  return generateVideoFromTextPromptFlow(input);
}

/**
 * Checks the status of an ongoing video generation operation.
 * @param input The operation name to check.
 * @returns The status of the video generation.
 */
export async function checkVideoGenerationStatus(input: CheckVideoStatusInput): Promise<CheckVideoStatusOutput> {
  return checkVideoGenerationStatusFlow(input);
}

const generateVideoFromTextPromptFlow = ai.defineFlow(
  {
    name: 'generateVideoFromTextPromptFlow',
    inputSchema: GenerateVideoFromTextPromptInputSchema,
    outputSchema: GenerateVideoFromTextPromptOutputSchema,
  },
  async input => {
    // Call our backend API instead of using Genkit's AI directly
    const videoClient = new VideoAPIClient();
    
    // Set auth token if provided
    if (input.authToken) {
      videoClient.setAuthToken(input.authToken);
    }
    
    // Prepare the request for our backend
    const request = {
      prompt: input.prompt,
      negativePrompt: input.negativePrompt,  // Pass negative prompt
      durationSeconds: input.durationSeconds || 8,
      aspectRatio: input.aspectRatio || '16:9',
      resolution: input.resolution || '1080p',
      startFrame: input.startImage,  // Pass frame images if provided
      endFrame: input.endImage,      // Pass frame images if provided
      includeAudio: input.includeAudio || false,  // Include audio flag
      guidelineIds: input.guidelineIds,  // Pass brand guideline IDs
    };

    try {
      const response = await videoClient.generateVideo(request);
      
      // Our backend returns operation_id directly in the response
      if (response.operationId) {
        return {operationName: response.operationId};
      }
      
      // For backward compatibility, check metadata as well
      if (response.metadata?.operation_id) {
        return {operationName: response.metadata.operation_id};
      }
      
      if (response.metadata?.operationName) {
        return {operationName: response.metadata.operationName};
      }
      
      // If no operation ID found, throw an error
      throw new Error('No operation ID returned from video generation');
    } catch (error: any) {
      throw new Error(`Failed to generate video: ${error.message}`);
    }
  }
);

const checkVideoGenerationStatusFlow = ai.defineFlow(
  {
    name: 'checkVideoGenerationStatusFlow',
    inputSchema: CheckVideoStatusInputSchema,
    outputSchema: CheckVideoStatusOutputSchema,
  },
  async input => {
    // Call our backend API to check video status
    const videoClient = new VideoAPIClient();
    
    // Set auth token if provided
    if (input.authToken) {
      videoClient.setAuthToken(input.authToken);
    }
    
    try {
      const status = await videoClient.checkVideoStatus(input.operationName);
      
      if (status.error) {
        return {done: true, error: status.error};
      }

      if (!status.done) {
        return {done: false};
      }

      // If done and has video URIs, return the first one
      if (status.videoUris && status.videoUris.length > 0) {
        // Our backend returns proxy URLs, not data URLs
        // The frontend video player will handle the proxy URL
        return {done: true, videoUri: status.videoUris[0]};
      }

      return {done: true, error: 'Video generation completed but no video URI was returned.'};
    } catch (error: any) {
      return {done: true, error: `Failed to check video status: ${error.message}`};
    }
  }
);
