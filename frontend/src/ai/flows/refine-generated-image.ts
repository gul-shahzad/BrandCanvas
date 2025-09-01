'use server';
/**
 * @fileOverview This file defines a Genkit flow for refining AI-generated images using additional text prompts.
 *
 * The flow takes an initial image (as a data URI) and a text prompt as input, and regenerates the image based on the prompt.
 *
 * @fileOverview A Genkit flow for refining AI-generated images.
 *
 * - `refineGeneratedImage` - A function that takes an image and a prompt and regenerates the image based on the prompt.
 * - `RefineGeneratedImageInput` - The input type for the refineGeneratedImage function.
 * - `RefineGeneratedImageOutput` - The return type for the refineGeneratedImage function.
 */

import {ai} from '@/ai/genkit';
import {z} from 'genkit';

const RefineGeneratedImageInputSchema = z.object({
  imageUri: z
    .string()
    .describe(
      'The URI of the image to refine, as a data URI that must include a MIME type and use Base64 encoding. Expected format: \'data:<mimetype>;base64,<encoded_data>\'.' // Ensure correct format
    ),
  prompt: z.string().describe('The text prompt to use for refining the image.'),
});

export type RefineGeneratedImageInput = z.infer<typeof RefineGeneratedImageInputSchema>;

const RefineGeneratedImageOutputSchema = z.object({
  refinedImageUri: z.string().describe('The URI of the refined image.'),
});

export type RefineGeneratedImageOutput = z.infer<typeof RefineGeneratedImageOutputSchema>;

export async function refineGeneratedImage(input: RefineGeneratedImageInput): Promise<RefineGeneratedImageOutput> {
  return refineGeneratedImageFlow(input);
}

const refineGeneratedImagePrompt = ai.definePrompt({
  name: 'refineGeneratedImagePrompt',
  input: {schema: RefineGeneratedImageInputSchema},
  output: {schema: RefineGeneratedImageOutputSchema},
  prompt: [
    {
      media: {url: '{{imageUri}}'},
    },
    {
      text: 'Refine the image using the following prompt: {{{prompt}}}',
    },
  ],
  model: 'googleai/gemini-2.0-flash-preview-image-generation',
  config: {
    responseModalities: ['TEXT', 'IMAGE'],
  },
});

const refineGeneratedImageFlow = ai.defineFlow(
  {
    name: 'refineGeneratedImageFlow',
    inputSchema: RefineGeneratedImageInputSchema,
    outputSchema: RefineGeneratedImageOutputSchema,
  },
  async input => {
    const {media} = await refineGeneratedImagePrompt(input);
    return {refinedImageUri: media!.url!};
  }
);
