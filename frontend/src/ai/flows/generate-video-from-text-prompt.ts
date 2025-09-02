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
import {googleAI} from '@genkit-ai/googleai';
import {z, media} from 'genkit';

// Define the input schema for the generateVideoFromTextPrompt flow.
const GenerateVideoFromTextPromptInputSchema = z.object({
  prompt: z.string().describe('The text prompt to use to generate the video.'),
  durationSeconds: z.number().optional().describe('The duration of the video in seconds.'),
  aspectRatio: z.string().optional().describe('The aspect ratio of the video.'),
  startImage: z.string().optional().describe('Base64-encoded start frame image.'),
  endImage: z.string().optional().describe('Base64-encoded end frame image.'),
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
    const generateConfig: any = {
      model: googleAI.model('veo-2.0-generate-001'),
      prompt: input.prompt,
      config: {
        durationSeconds: input.durationSeconds || 5,
        aspectRatio: input.aspectRatio || '16:9',
      },
    };

    // Add frame images if provided
    if (input.startImage || input.endImage) {
      const mediaInputs: any[] = [];
      if (input.startImage) {
        mediaInputs.push({ url: input.startImage, metadata: { frameType: 'start' } });
      }
      if (input.endImage) {
        mediaInputs.push({ url: input.endImage, metadata: { frameType: 'end' } });
      }
      generateConfig.media = mediaInputs;
    }

    const {operation} = await ai.generate(generateConfig);

    if (!operation) {
      throw new Error('Expected the model to return an operation');
    }

    return {operationName: operation.name};
  }
);

const checkVideoGenerationStatusFlow = ai.defineFlow(
  {
    name: 'checkVideoGenerationStatusFlow',
    inputSchema: CheckVideoStatusInputSchema,
    outputSchema: CheckVideoStatusOutputSchema,
  },
  async input => {
    let operation = await ai.getOperation(input);

    if (operation.error) {
      return {done: true, error: operation.error.message};
    }

    if (!operation.done) {
      return {done: false};
    }

    const videoPart = operation.output?.message?.content.find(p => !!p.media);
    if (!videoPart || !videoPart.media) {
      return {done: true, error: 'Failed to find the generated video in the operation result.'};
    }

    const b64 = await media.toB64(videoPart.media);
    const videoUri = `data:${videoPart.media.contentType || 'video/mp4'};base64,${b64}`;

    return {done: true, videoUri};
  }
);
