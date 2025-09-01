// 'use server';
/**
 * @fileOverview Processes brand guidelines from PDF or text format and stores them for asset analysis.
 *
 * - processBrandGuidelines - Processes brand guidelines and extracts key information.
 * - ProcessBrandGuidelinesInput - The input type for processBrandGuidelines.
 * - ProcessBrandGuidelinesOutput - The return type for processBrandGuidelines.
 */

'use server';

import {ai} from '@/ai/genkit';
import {z} from 'genkit';

const ProcessBrandGuidelinesInputSchema = z.object({
  guidelinesContent: z.string().describe('The content of the brand guidelines in text or PDF format.'),
  category: z.string().describe('The category of the brand guidelines (e.g., LinkedIn, TikTok).'),
});

export type ProcessBrandGuidelinesInput = z.infer<typeof ProcessBrandGuidelinesInputSchema>;

const ProcessBrandGuidelinesOutputSchema = z.object({
  summary: z.string().describe('A summary of the brand guidelines.'),
  keywords: z.array(z.string()).describe('Keywords extracted from the brand guidelines.'),
});

export type ProcessBrandGuidelinesOutput = z.infer<typeof ProcessBrandGuidelinesOutputSchema>;

export async function processBrandGuidelines(input: ProcessBrandGuidelinesInput): Promise<ProcessBrandGuidelinesOutput> {
  return processBrandGuidelinesFlow(input);
}

const processBrandGuidelinesPrompt = ai.definePrompt({
  name: 'processBrandGuidelinesPrompt',
  input: {schema: ProcessBrandGuidelinesInputSchema},
  output: {schema: ProcessBrandGuidelinesOutputSchema},
  prompt: `You are an AI assistant specialized in processing brand guidelines.
  Your task is to analyze the provided brand guidelines content and extract key information.
  Specifically, you should provide a concise summary of the guidelines and identify relevant keywords.

  Brand Guidelines Content: {{{guidelinesContent}}}
  Category: {{{category}}}

  Summary:
  Keywords:`, // Ensure output matches the schema
});

const processBrandGuidelinesFlow = ai.defineFlow(
  {
    name: 'processBrandGuidelinesFlow',
    inputSchema: ProcessBrandGuidelinesInputSchema,
    outputSchema: ProcessBrandGuidelinesOutputSchema,
  },
  async input => {
    const {output} = await processBrandGuidelinesPrompt(input);
    return output!;
  }
);
