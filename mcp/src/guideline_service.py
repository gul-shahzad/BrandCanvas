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

import logging
from google import genai
from google.genai import types
from fastapi import HTTPException, status

from .models import Category, Guideline, GuidelineResponse


logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


GUIDELINE_EXTRACTION_PROMPT = """
You are an expert in brand marketing and identity. Your task is to analyze the provided
brand guideline document and extract its core components into a structured JSON format.

The document is provided as a file.

Analyze the document and generate a JSON object containing:
1.  `name`: A concise and descriptive name for the guideline document
     (e.g., "Acme Corp Visual Identity Guide 2024").
2.  `description`: A brief, one-sentence summary of the guideline's purpose.
3.  `applicable_categories`: A list of categories where this guideline applies.
     Choose from: {categories}.
4.  `criteria`: A list of specific, actionable rules from the document.
    For each criterion, provide:
    - `name`: A short title for the rule (e.g., "Logo Clear Space").
    - `criterion_value`: The exact rule or instruction from the document.
    - `severity`: The importance of the rule. Assign 'BLOCKER' if the rule is a "must"
    or "always" and 'WARNING' if it is a "should" or a recommendation.

Your output MUST be a single JSON object. Do not include any other text or explanations
before or after the JSON.

Example Output Format:
{{
  "name": "Example Brand Guide",
  "description": "Guidelines for visual and written content.",
  "applicable_categories": ["IMAGE", "VIDEO"],
  "criteria": [
    {{
      "name": "Logo Usage",
      "criterion_value": "The company logo must always be displayed in the top-left
      corner and should not be altered.",
      "severity": "BLOCKER"
    }},
    {{
      "name": "Primary Color Palette",
      "criterion_value": "Use primarily blue (#0000FF) and white (#FFFFFF) for all
      marketing materials.",
      "severity": "WARNING"
    }}
  ]
}}

Now, analyze the provided document and generate the JSON.
"""


class GuidelineService:
  def __init__(self, project_id: str, location: str, model_name: str):
    self.project_id = project_id
    self.location = location
    self.model_name = model_name

  async def extract_guideline_from_doc(self, file_uri: str, mime_type: str) -> Guideline:
    """Extracts structured guideline data from a document using Gemini."""
    try:
      client = genai.Client(
        vertexai=True,
        project=self.project_id,
        location=self.location,
      )
      category_enums = [cat.value for cat in Category]
      prompt = GUIDELINE_EXTRACTION_PROMPT.format(categories=", ".join(category_enums))
      guideline_file = types.Part.from_uri(file_uri=file_uri, mime_type=mime_type)
      contents = types.Content(
        role="user",
        parts=[types.Part.from_text(text=prompt), guideline_file],
      )

      logger.info("Sending document to Gemini for extraction: %s...", file_uri)
      response = await client.aio.models.generate_content(
        model=self.model_name,
        contents=contents,
        config={
          "response_mime_type": "application/json",
          "response_schema": GuidelineResponse,
        },
      )
      if not response.parsed:
        raise HTTPException(
          status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
          detail="Failed to extract guideline criteria from document.",
        )

      logger.info("Parsing Gemini response into Guideline model... %r", response.parsed)
      guideline_response = GuidelineResponse.model_validate(response.parsed)
      guideline = Guideline(
        name=guideline_response.name,
        description=guideline_response.description,
        criteria=guideline_response.criteria,
        applicable_categories=guideline_response.applicable_categories,
        file_uri=file_uri,
      )
      logger.info("Successfully extracted guideline data from Gemini.")
      return guideline
    except Exception as e:
      logger.error(f"Error during Gemini processing: {e}")
      raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=f"Failed to process document with AI: {str(e)}",
      ) from e
