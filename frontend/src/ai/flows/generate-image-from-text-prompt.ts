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
  inputImages: z.array(z.string()).optional().describe('Optional array of base64-encoded input images for reference (up to 4 images).'),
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
    const generateConfig: any = {
      model: 'googleai/imagen-4.0-fast-generate-001',
      prompt: input.prompt,
    };

    // Add input images if provided
    if (input.inputImages && input.inputImages.length > 0) {
      generateConfig.media = input.inputImages.map((imageData: string) => ({
        url: imageData,
      }));
    }

    const {media} = await ai.generate(generateConfig);

    return {image: media.url!};
  }
);
