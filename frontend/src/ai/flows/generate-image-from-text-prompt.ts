'use server';
/**
 * @fileOverview Generates images from text prompts.
 *
 * - generateImageFromTextPrompt - A function that generates an image from a text prompt.
 * - GenerateImageFromTextPromptInput - The input type for the generateImageFromTextPrompt function.
 * - GenerateImageFromTextPromptOutput - The return type for the generateImageFromTextPrompt function.
 */

import {ai} from '@/ai/genkit';
import {z} from 'genkit';

const GenerateImageFromTextPromptInputSchema = z.object({
  prompt: z.string().describe('The text prompt to use to generate the image.'),
});

export type GenerateImageFromTextPromptInput = z.infer<
  typeof GenerateImageFromTextPromptInputSchema
>;

const GenerateImageFromTextPromptOutputSchema = z.object({
  image: z
    .string()
    .describe(
      'The generated image as a data URI that must include a MIME type and use Base64 encoding. Expected format: \'data:<mimetype>;base64,<encoded_data>\'.' // keep the single quotes in the string
    ),
});

export type GenerateImageFromTextPromptOutput = z.infer<
  typeof GenerateImageFromTextPromptOutputSchema
>;

export async function generateImageFromTextPrompt(
  input: GenerateImageFromTextPromptInput
): Promise<GenerateImageFromTextPromptOutput> {
  return generateImageFromTextPromptFlow(input);
}

const generateImageFromTextPromptFlow = ai.defineFlow(
  {
    name: 'generateImageFromTextPromptFlow',
    inputSchema: GenerateImageFromTextPromptInputSchema,
    outputSchema: GenerateImageFromTextPromptOutputSchema,
  },
  async input => {
    const {media} = await ai.generate({
      model: 'googleai/imagen-4.0-fast-generate-001',
      prompt: input.prompt,
    });

    return {image: media.url!};
  }
);
