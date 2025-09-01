import vertexai
from vertexai import Client, types
import pandas as pd

PROJECT_ID = "brand-aligner-2" 
LOCATION = "us-central1"


vertexai.init(project=PROJECT_ID, location=LOCATION)

client = Client(project="brand-aligner-2", location="us-central1")


# Create an evaluation dataset
prompts = [
    "Snow blanketed rocky mountains surround and shadow deep canyons. the canyons bend through the high elevated mountain peaks. black and white",
    "Lush green valley is carved between rocky cliffs. the valley winds through the high elevated rock faces. misty morning",
    "A couple in formal evening wear going home get caught in a heavy downpour with umbrellas",
    "Two friends, dressed in casual summer clothes, are caught in a light summer rain while running home",
    "A tranquil tableau of in the heart of the Utah desert, a massive sandstone arch spanned the horizon",
    "A eerie panorama of the Arizona desert, with ancient ruins silhouetted against the setting sun",
    "Few big purple plums rotating on the turntable. water drops appear on the skin during rotation. isolated on the white background. close-up",
    "A large red apple rotating on the turntable. water drops appear on the skin during rotation. isolated on the black background. close-up",
    "A boat sailing leisurely along the Seine River with the Eiffel Tower in background",
    "A boat cruising rapidly along the Thames River with Big Ben behind",
]
videos = [
    '{"contents": [{"parts": [{"file_data": {"mime_type": "video/mp4", "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/videos/mountain.mp4"}}]}]}',
    '{"contents": [{"parts": [{"file_data": {"mime_type": "video/mp4", "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/videos/mountain.mp4"}}]}]}',
    '{"contents": [{"parts": [{"file_data": {"mime_type": "video/mp4", "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/videos/couple.mp4"}}]}]}',
    '{"contents": [{"parts": [{"file_data": {"mime_type": "video/mp4", "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/videos/couple.mp4"}}]}]}',
    '{"contents": [{"parts": [{"file_data": {"mime_type": "video/mp4", "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/videos/desert.mp4"}}]}]}',
    '{"contents": [{"parts": [{"file_data": {"mime_type": "video/mp4", "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/videos/desert.mp4"}}]}]}',
    '{"contents": [{"parts": [{"file_data": {"mime_type": "video/mp4", "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/videos/plum.mp4"}}]}]}',
    '{"contents": [{"parts": [{"file_data": {"mime_type": "video/mp4", "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/videos/plum.mp4"}}]}]}',
    '{"contents": [{"parts": [{"file_data": {"mime_type": "video/mp4", "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/videos/boat.mp4"}}]}]}',
    '{"contents": [{"parts": [{"file_data": {"mime_type": "video/mp4", "file_uri": "gs://cloud-samples-data/generative-ai/evaluation/videos/boat.mp4"}}]}]}',
]

prompts_df = pd.DataFrame(
    {
        "prompt": prompts,
        "video": videos,
    }
)

# Get responses from one or multiple models
eval_dataset = client.evals.run_inference(model="gemini-2.5-flash", src=prompts_df)

# Define the evaluation metrics and run the evaluation job
eval_result = client.evals.evaluate(
    dataset=eval_dataset,
    metrics=[types.RubricMetric.GENERAL_QUALITY]
)

# View the evaluation results
eval_result.show()