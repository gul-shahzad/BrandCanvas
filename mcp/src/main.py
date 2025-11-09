# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import asyncio
import logging
import os
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
import uvicorn

from .eval_service import EvalService
from .guideline_service import GuidelineService
from .models import EvaluationRequest, Guideline, AssetEvaluation, GuidelineRequest

load_dotenv(override=True)


# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

app = FastAPI()

PROJECT_ID = os.getenv("PROJECT_ID")
LOCATION = os.getenv("LOCATION")
MODEL_NAME = os.getenv("MODEL_NAME")

eval_service = EvalService(project_id=PROJECT_ID, location=LOCATION, model_name=MODEL_NAME)
guideline_service = GuidelineService(project_id=PROJECT_ID, location=LOCATION, model_name=MODEL_NAME)


@app.post("/process_guideline", response_model=Guideline)
async def process_guideline(request: GuidelineRequest):
  try:
    guideline = await guideline_service.extract_guideline_from_doc(
      file_uri=request.file_uri, mime_type=request.mime_type
    )
    return guideline
  except Exception as e:
    logger.error(f"Error processing guideline: {e}")
    raise HTTPException(status_code=500, detail=str(e))


@app.post("/evaluate", response_model=list[AssetEvaluation])
async def evaluate(request: EvaluationRequest):
  """Evaluates a list of assets against guidelines concurrently."""
  try:
    tasks = [
      eval_service.evaluate_asset(
        asset=asset,
        guidelines=request.guidelines,
        additional_guidance=request.additional_guidance,
      )
      for asset in request.assets
    ]
    asset_evaluations = await asyncio.gather(*tasks)
    return asset_evaluations
  except Exception as e:
    logger.error(f"Error during concurrent asset evaluation: {e}")
    raise HTTPException(status_code=500, detail=str(e))


@app.post("/evaluate_asset", response_model=AssetEvaluation)
async def evaluate(request: EvaluationRequest):
  """Evaluates a list of assets against guidelines concurrently."""
  try:
    asset_evaluation = eval_service.evaluate_asset(
      asset=request.assets[0],
      guidelines=request.guidelines,
      additional_guidance=request.additional_guidance,
    )
    return asset_evaluation
  except Exception as e:
    logger.error(f"Error during concurrent asset evaluation: {e}")
    raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
  uvicorn.run(app, host="0.0.0.0", port=8080)
