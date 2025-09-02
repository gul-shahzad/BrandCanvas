'use server';
/**
 * @fileOverview This file defines flows for generating videos from text prompts.
 *
 * It uses the backend API to generate videos with Veo 3.0 through Vertex AI.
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

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

// Define the input schema for the generateVideoFromTextPrompt flow.
const GenerateVideoFromTextPromptInputSchema = z.object({
  prompt: z.string().describe('The text prompt to use to generate the video.'),
  durationSeconds: z.number().optional().describe('The duration of the video in seconds.'),
  aspectRatio: z.string().optional().describe('The aspect ratio of the video.'),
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
    try {
      console.log('Starting video generation with backend API:', input.prompt);
      
      // Call backend API to generate video
      const response = await fetch(`${API_URL}/api/v1/video/generate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          prompt: input.prompt,
          aspect_ratio: input.aspectRatio || '16:9',
          duration_seconds: input.durationSeconds || 8,
          include_audio: true,
          output_format: 'MP4',
        }),
      });

      if (!response.ok) {
        const error = await response.text();
        throw new Error(`Backend API error: ${error}`);
      }

      const data = await response.json();
      
      // Check if we got an operation ID for polling
      if (data.operation_id) {
        console.log('Video generation started with operation ID:', data.operation_id);
        return {operationName: data.operation_id};
      }
      
      // If videos are immediately available (unlikely with Veo)
      if (data.videos && data.videos.length > 0) {
        const videoUri = `data:video/mp4;base64,${data.videos[0]}`;
        const operationName = `complete-${Date.now()}`;
        const encodedData = Buffer.from(JSON.stringify({
          videoUri,
          done: true,
        })).toString('base64');
        return {operationName: `${operationName}:${encodedData}`};
      }
      
      throw new Error('No operation ID or video data returned from backend');
      
    } catch (error) {
      console.error('Error in video generation flow:', error);
      const errorMessage = error instanceof Error ? error.message : 'Unknown error occurred';
      throw new Error(`Video generation failed: ${errorMessage}`);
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
    try {
      // Check for encoded data in the operation name (for immediate results)
      if (input.operationName.includes(':')) {
        const parts = input.operationName.split(':');
        if (parts.length === 2) {
          try {
            const decoded = JSON.parse(Buffer.from(parts[1], 'base64').toString());
            if (decoded.done && decoded.videoUri) {
              return {
                done: true,
                videoUri: decoded.videoUri
              };
            }
          } catch (e) {
            console.error('Failed to decode operation data:', e);
          }
        }
      }

      // Otherwise, poll the backend for operation status
      console.log('Checking video status for operation:', input.operationName);
      
      const response = await fetch(`${API_URL}/api/v1/video/status/${input.operationName}`, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        },
      });

      if (!response.ok) {
        const error = await response.text();
        console.error('Backend status check error:', error);
        return {
          done: true,
          error: `Failed to check video status: ${error}`
        };
      }

      const status = await response.json();
      
      // Operation complete with video
      if (status.done && status.video_uris && status.video_uris.length > 0) {
        // The backend returns proxy URLs that stream through the API
        let videoUri = status.video_uris[0];
        console.log('Raw video URI from backend:', videoUri);
        
        // If it's a relative URL (proxy), make it absolute
        if (videoUri.startsWith('/')) {
          videoUri = `${API_URL}${videoUri}`;
          console.log('Converted to absolute URL:', videoUri);
        }
        
        return {
          done: true,
          videoUri: videoUri
        };
      }
      
      // Operation failed
      if (status.done && status.error) {
        return {
          done: true,
          error: status.error
        };
      }
      
      // Still processing
      if (!status.done) {
        return {
          done: false
        };
      }
      
      // Unknown state
      return {
        done: true,
        error: 'Video generation completed but no video was produced.'
      };
      
    } catch (error) {
      console.error('Error checking video status:', error);
      const errorMessage = error instanceof Error ? error.message : 'Unknown error occurred';
      return {
        done: true,
        error: `Unable to check video generation status: ${errorMessage}`
      };
    }
  }
);
