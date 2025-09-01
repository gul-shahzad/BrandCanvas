// This file is machine-generated - edit at your own risk.

'use server';

/**
 * @fileOverview An AI agent that scores the alignment of an asset with brand guidelines.
 *
 * - generateAlignmentScore - A function that handles the alignment scoring process.
 * - GenerateAlignmentScoreInput - The input type for the generateAlignmentScore function.
 * - GenerateAlignmentScoreOutput - The return type for the generateAlignmentScore function.
 */

import {ai} from '@/ai/genkit';
import {z} from 'genkit';

const GenerateAlignmentScoreInputSchema = z.object({
  assetDataUri: z
    .string()
    .describe(
      "The asset to be scored, as a data URI that must include a MIME type and use Base64 encoding. Expected format: 'data:<mimetype>;base64,<encoded_data>'."
    ),
  brandGuideline: z.string().describe('The brand guidelines to use for scoring.'),
});
export type GenerateAlignmentScoreInput = z.infer<typeof GenerateAlignmentScoreInputSchema>;

const GenerateAlignmentScoreOutputSchema = z.object({
  score: z.number().describe('The alignment score of the asset with the brand guidelines, from 0 to 1.'),
  justification: z.string().describe('The justification for the alignment score.'),
});
export type GenerateAlignmentScoreOutput = z.infer<typeof GenerateAlignmentScoreOutputSchema>;

export async function generateAlignmentScore(input: GenerateAlignmentScoreInput): Promise<GenerateAlignmentScoreOutput> {
  return generateAlignmentScoreFlow(input);
}

const prompt = ai.definePrompt({
  name: 'generateAlignmentScorePrompt',
  input: {schema: GenerateAlignmentScoreInputSchema},
  output: {schema: GenerateAlignmentScoreOutputSchema},
  prompt: `You are an expert brand alignment specialist.

You will score the alignment of an asset with brand guidelines, and justify your score.

Score from 0 to 1, where 0 is not aligned at all, and 1 is perfectly aligned.

Brand Guidelines: {{{brandGuideline}}}
Asset: {{media url=assetDataUri}}

Score: 
Justification:`,
});

const generateAlignmentScoreFlow = ai.defineFlow(
  {
    name: 'generateAlignmentScoreFlow',
    inputSchema: GenerateAlignmentScoreInputSchema,
    outputSchema: GenerateAlignmentScoreOutputSchema,
  },
  async input => {
    const {output} = await prompt(input);
    return output!;
  }
);
