import { config } from 'dotenv';
config();

import '@/ai/flows/generate-image-from-text-prompt.ts';
import '@/ai/flows/generate-alignment-score.ts';
import '@/ai/flows/process-brand-guidelines.ts';
import '@/ai/flows/customize-alignment-rubric.ts';
import '@/ai/flows/refine-generated-image.ts';
import '@/ai/flows/generate-video-from-text-prompt.ts';
