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
import uuid
from datetime import UTC, datetime
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException, status

from backend.core.auth import get_current_user_multi
from backend.core.config import settings
from backend.core.models import (
  Campaign,
  CampaignCreateRequest,
  CampaignEvaluationResult,
  CampaignStatus,
  CampaignStatusUpdateRequest,
  CampaignUpdateRequest,
  Report,
  ReportStatus,
)
from backend.core.storage import firestore_db, get_asset_group
from backend.eval.service import EvalService

logger = logging.getLogger(__name__)

router = APIRouter(
  prefix="/campaigns",
  tags=["campaigns"],
)

reports_router = APIRouter(
  prefix="/reports",
  tags=["reports"],
)


async def _populate_campaign_assets(campaign: Campaign) -> None:
  """Populate campaign with full asset data from asset_ids."""
  if campaign.asset_ids:
    populated_assets = []
    for asset_id in campaign.asset_ids:
      asset = await get_asset_group(asset_id)
      if asset:
        populated_assets.append(asset)
    campaign.assets = populated_assets
  else:
    campaign.assets = []


@router.get(
  "",
  status_code=status.HTTP_200_OK,
  response_model=list[Campaign],
)
async def list_campaigns(
  current_user: dict = Depends(get_current_user_multi),
) -> list[Campaign]:
  """Lists all campaigns."""
  logger.info("Listing all campaigns")
  campaigns = []
  async for doc in firestore_db.collection("campaigns").stream():
    campaign_data = doc.to_dict()
    # Ensure asset_ids field exists for backward compatibility
    if "asset_ids" not in campaign_data:
      campaign_data["asset_ids"] = []
    campaign = Campaign(**campaign_data)

    # Populate assets from asset_ids
    await _populate_campaign_assets(campaign)

    campaigns.append(campaign)
  return campaigns


@router.get(
  "/{campaign_id}",
  status_code=status.HTTP_200_OK,
  response_model=Campaign,
)
async def get_campaign(campaign_id: str, current_user: dict = Depends(get_current_user_multi)) -> Campaign:
  """Retrieves a single campaign by ID."""
  logger.info(f"Retrieving campaign {campaign_id}")
  doc_ref = firestore_db.collection("campaigns").document(campaign_id)
  doc = await doc_ref.get()
  if not doc.exists:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")

  campaign_data = doc.to_dict()
  # Ensure asset_ids field exists for backward compatibility
  if "asset_ids" not in campaign_data:
    campaign_data["asset_ids"] = []
  campaign = Campaign(**campaign_data)

  # Populate assets from asset_ids
  await _populate_campaign_assets(campaign)

  return campaign


@router.post(
  "",
  status_code=status.HTTP_201_CREATED,
  response_model=Campaign,
)
async def create_campaign(
  campaign_create: CampaignCreateRequest, current_user: dict = Depends(get_current_user_multi)
) -> Campaign:
  """Creates a new campaign in DRAFT status."""
  logger.info(f"Creating new campaign with name: {campaign_create.name}")
  campaign_id = str(uuid.uuid4())
  campaign_version_id = str(uuid.uuid4())
  campaign = Campaign(
    campaign_id=campaign_id,
    campaign_version_id=campaign_version_id,
    campaign_status=CampaignStatus.DRAFT,
    name=campaign_create.name,
    description=campaign_create.description,
    additional_guidance=campaign_create.additional_guidance or "",
    asset_ids=campaign_create.asset_ids,
    guidelines=campaign_create.guidelines,
    created_at=datetime.now(UTC),
    last_updated=datetime.now(UTC),
  )

  # Save campaign with only asset_ids (not full asset data)
  campaign_data = campaign.model_dump(mode="json", exclude={"assets"})

  await firestore_db.collection("campaigns").document(campaign_id).set(campaign_data)

  # Populate assets for the response
  await _populate_campaign_assets(campaign)

  return campaign


@router.put(
  "/{campaign_id}",
  status_code=status.HTTP_200_OK,
  response_model=Campaign,
)
async def update_campaign(
  campaign_id: str,
  campaign_update: CampaignUpdateRequest,
  current_user: dict = Depends(get_current_user_multi),
) -> Campaign:
  """Updates a campaign (e.g., add/remove assets)."""
  logger.info(f"Updating campaign {campaign_id}")
  doc_ref = firestore_db.collection("campaigns").document(campaign_id)
  doc = await doc_ref.get()
  if not doc.exists:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")

  campaign_data = doc.to_dict()
  # Ensure asset_ids field exists for backward compatibility
  if "asset_ids" not in campaign_data:
    campaign_data["asset_ids"] = []
  current_campaign = Campaign(**campaign_data)

  update_data = campaign_update.model_dump(exclude_unset=True, exclude={"assets"})

  # Handle asset_ids updates
  if "asset_ids" in update_data:
    new_asset_ids = update_data["asset_ids"]

    # Clear campaign_id from assets that were removed
    current_asset_ids = set(current_campaign.asset_ids)
    new_asset_ids_set = set(new_asset_ids)
    removed_asset_ids = current_asset_ids - new_asset_ids_set

    # Update removed assets in the asset collection to clear their campaign_id
    for asset_id in removed_asset_ids:
      asset_doc_ref = firestore_db.collection("asset_groups").document(asset_id)
      asset_doc = await asset_doc_ref.get()
      if asset_doc.exists:
        await asset_doc_ref.update({"campaign_id": None})

    # Update new/existing assets in the asset collection with campaign_id
    for asset_id in new_asset_ids:
      asset_doc_ref = firestore_db.collection("asset_groups").document(asset_id)
      asset_doc = await asset_doc_ref.get()
      if asset_doc.exists:
        asset_data = asset_doc.to_dict()
        # Check if asset is already assigned to another campaign
        if asset_data.get("campaign_id") and asset_data["campaign_id"] != campaign_id:
          raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Asset {asset_id} is already assigned to another campaign",
          )
        await asset_doc_ref.update({"campaign_id": campaign_id})

  update_data["campaign_version_id"] = str(uuid.uuid4())
  update_data["last_updated"] = datetime.now(UTC)

  await doc_ref.update(update_data)

  updated_doc = await doc_ref.get()
  updated_campaign_data = updated_doc.to_dict()
  # Ensure asset_ids field exists
  if "asset_ids" not in updated_campaign_data:
    updated_campaign_data["asset_ids"] = []
  campaign = Campaign(**updated_campaign_data)

  # Populate assets for the response
  await _populate_campaign_assets(campaign)

  return campaign


@router.post(
  "/{campaign_id}/evaluate",
  status_code=status.HTTP_202_ACCEPTED,
  response_model=Report,
)
async def evaluate_campaign(campaign_id: str, current_user: dict = Depends(get_current_user_multi)) -> Report:
  """Starts an asynchronous brand alignment evaluation on a set of assets against guidelines."""
  logger.info(f"Triggering evaluation for campaign {campaign_id}")
  doc_ref = firestore_db.collection("campaigns").document(campaign_id)
  doc = await doc_ref.get()
  if not doc.exists:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")

  campaign_data = doc.to_dict()
  # Ensure asset_ids field exists
  if "asset_ids" not in campaign_data:
    campaign_data["asset_ids"] = []
  campaign = Campaign(**campaign_data)

  # Populate assets before validation
  await _populate_campaign_assets(campaign)

  # Validate campaign has assets and guidelines
  if not campaign.assets:
    raise HTTPException(
      status_code=status.HTTP_400_BAD_REQUEST,
      detail="Campaign has no assets to evaluate",
    )
  if not campaign.guidelines:
    raise HTTPException(
      status_code=status.HTTP_400_BAD_REQUEST,
      detail="Campaign has no guidelines to evaluate against",
    )

  # Create initial report with pending status
  report_id = str(uuid.uuid4())
  report = Report(
    report_id=report_id,
    campaign_id=campaign_id,
    status=ReportStatus.PENDING,
    total_assets=len(campaign.assets),
    current_step="Initializing evaluation...",
  )
  await firestore_db.collection("reports").document(report_id).set(report.model_dump(mode="json"))

  # Start evaluation task in the background using asyncio.create_task
  # This runs truly asynchronously without blocking the server
  asyncio.create_task(run_evaluation_async(report_id, campaign))

  return report


@reports_router.get(
  "/{report_id}",
  status_code=status.HTTP_200_OK,
  response_model=Report,
)
async def get_report(report_id: str, current_user: dict = Depends(get_current_user_multi)) -> Report:
  """Retrieves the evaluation report."""
  logger.info(f"Retrieving report {report_id}")
  doc_ref = firestore_db.collection("reports").document(report_id)
  doc = await doc_ref.get()
  if not doc.exists:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

  report = Report(**doc.to_dict())
  return report


@router.get(
  "/{campaign_id}/reports",
  status_code=status.HTTP_200_OK,
  response_model=list[Report],
)
async def list_campaign_reports(campaign_id: str, current_user: dict = Depends(get_current_user_multi)) -> list[Report]:
  """Lists all evaluation reports for a campaign."""
  logger.info(f"Listing reports for campaign {campaign_id}")
  reports = []
  # Query reports for this campaign, ordered by creation date (newest first)
  query = firestore_db.collection("reports").where("campaign_id", "==", campaign_id)
  async for doc in query.stream():
    report_data = doc.to_dict()
    if report_data:  # Ensure we have data
      reports.append(Report(**report_data))

  # Sort by created_at in descending order (newest first)
  reports.sort(key=lambda r: r.created_at, reverse=True)
  return reports


@router.patch(
  "/{campaign_id}/status",
  status_code=status.HTTP_200_OK,
  response_model=Campaign,
)
async def update_campaign_status(
  campaign_id: str,
  status_update: CampaignStatusUpdateRequest,
  current_user: dict = Depends(get_current_user_multi),
) -> Campaign:
  """Updates the status of a campaign."""
  logger.info(f"Updating campaign {campaign_id} status to {status_update.campaign_status}")
  doc_ref = firestore_db.collection("campaigns").document(campaign_id)
  doc = await doc_ref.get()
  if not doc.exists:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")

  campaign = Campaign(**doc.to_dict())
  current_status = campaign.campaign_status
  new_status = status_update.campaign_status

  # Validate status transitions
  valid_transitions = {
    CampaignStatus.DRAFT: [CampaignStatus.PENDING_APPROVAL],
    CampaignStatus.PENDING_APPROVAL: [
      CampaignStatus.DRAFT,
      CampaignStatus.APPROVED,
      CampaignStatus.REJECTED,
    ],
    CampaignStatus.APPROVED: [CampaignStatus.DRAFT],
    CampaignStatus.REJECTED: [CampaignStatus.DRAFT],
  }

  if new_status not in valid_transitions.get(current_status, []):
    raise HTTPException(
      status_code=status.HTTP_400_BAD_REQUEST,
      detail=f"Invalid status transition from {current_status.value} to {new_status.value}",
    )

  await doc_ref.update(
    {
      "campaign_status": new_status.value,
      "campaign_version_id": str(uuid.uuid4()),
      "last_updated": datetime.now(UTC),
    }
  )

  updated_doc = await doc_ref.get()
  campaign_data = updated_doc.to_dict()
  # Ensure asset_ids field exists
  if "asset_ids" not in campaign_data:
    campaign_data["asset_ids"] = []
  campaign = Campaign(**campaign_data)

  # Populate assets for the response
  await _populate_campaign_assets(campaign)

  return campaign


@router.delete(
  "/{campaign_id}",
  status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_campaign(campaign_id: str, current_user: dict = Depends(get_current_user_multi)) -> None:
  """Deletes a campaign and clears campaign_id from associated assets."""
  logger.info(f"Deleting campaign {campaign_id}")
  doc_ref = firestore_db.collection("campaigns").document(campaign_id)
  doc = await doc_ref.get()
  if not doc.exists:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")

  campaign_data = doc.to_dict()
  # Ensure asset_ids field exists
  if "asset_ids" not in campaign_data:
    campaign_data["asset_ids"] = []
  campaign = Campaign(**campaign_data)

  # Clear campaign_id from all associated assets
  if campaign.asset_ids:
    for asset_id in campaign.asset_ids:
      asset_doc_ref = firestore_db.collection("asset_groups").document(asset_id)
      asset_doc = await asset_doc_ref.get()
      if asset_doc.exists:
        await asset_doc_ref.update({"campaign_id": None})
        logger.info(f"Cleared campaign_id from asset {asset_id}")

  # Delete the campaign document
  await doc_ref.delete()
  logger.info(f"Campaign {campaign_id} deleted successfully")
  return


async def run_evaluation_async(report_id: str, campaign: Campaign) -> None:
  """Run campaign evaluation asynchronously and update report status."""
  logger.info(f"Starting async evaluation for report {report_id}")

  try:
    # Update status to IN_PROGRESS
    await (
      firestore_db.collection("reports")
      .document(report_id)
      .update(
        {
          "status": ReportStatus.IN_PROGRESS.value,
          "current_step": "Starting evaluation...",
          "updated_at": datetime.now(UTC),
        }
      )
    )

    # Get evaluator instance and event loop
    evaluator = get_campaign_evaluator()
    loop = asyncio.get_event_loop()

    # Custom evaluate method with progress updates
    all_asset_evaluations = []
    total_assets = len(campaign.assets)

    for idx, asset_group in enumerate(campaign.assets):
      asset_version = asset_group.active_version

      # Update progress for each asset
      current_progress = int((idx / total_assets) * 100)
      await (
        firestore_db.collection("reports")
        .document(report_id)
        .update(
          {
            "progress": current_progress,
            "current_step": f"Evaluating asset {idx + 1} of {total_assets}: {asset_group.name}",
            "completed_assets": idx,
            "updated_at": datetime.now(UTC),
          }
        )
      )

      # Run the synchronous evaluate_asset method in a thread pool to avoid blocking
      try:
        asset_evaluation = await loop.run_in_executor(
          None,  # Use default ThreadPoolExecutor
          evaluator.evaluate_asset,
          asset_group.id,
          asset_version.gcs_path,
          asset_version.source_prompt,
          campaign.guidelines,
          campaign.additional_guidance,
        )
        all_asset_evaluations.append(asset_evaluation)
      except Exception as e:
        logger.error(f"Error evaluating asset {asset_group.id}: {e}")
        # Continue with other assets even if one fails
        continue

    # Calculate final scores
    if all_asset_evaluations:
      all_scores = [ae.final_score for ae in all_asset_evaluations]
      mean_score = sum(all_scores) / len(all_scores) if all_scores else 0

      campaign_eval_result = CampaignEvaluationResult(
        campaign_id=campaign.campaign_id,
        mean_score=mean_score,
        results=all_asset_evaluations,
      )

      # Update report with completed status and results
      await (
        firestore_db.collection("reports")
        .document(report_id)
        .update(
          {
            "status": ReportStatus.COMPLETED.value,
            "progress": 100,
            "current_step": "Evaluation completed",
            "completed_assets": total_assets,
            "result": campaign_eval_result.model_dump(mode="json"),
            "updated_at": datetime.now(UTC),
          }
        )
      )

      # Update individual asset groups with their evaluation scores
      try:
        logger.info(f"Updating {len(all_asset_evaluations)} asset groups with evaluation scores")
        for asset_eval in all_asset_evaluations:
          asset_doc_ref = firestore_db.collection("asset_groups").document(asset_eval.asset_id)
          asset_doc = await asset_doc_ref.get()
          if asset_doc.exists:
            await asset_doc_ref.update(
              {
                "evaluation_score": asset_eval.model_dump(mode="json"),
                "last_updated": datetime.now(UTC),
              }
            )
            logger.info(f"Updated asset {asset_eval.asset_id} with evaluation score")
      except Exception as e:
        logger.error(f"Failed to update asset evaluations: {e}")
        # Don't fail the whole evaluation if asset updates fail

      logger.info(f"Evaluation completed for report {report_id}")
    else:
      # No successful evaluations
      await (
        firestore_db.collection("reports")
        .document(report_id)
        .update(
          {
            "status": ReportStatus.FAILED.value,
            "error_message": "No assets could be evaluated successfully",
            "updated_at": datetime.now(UTC),
          }
        )
      )

  except Exception as e:
    logger.error(f"Error during async evaluation for report {report_id}: {e}", exc_info=True)
    try:
      await (
        firestore_db.collection("reports")
        .document(report_id)
        .update(
          {
            "status": ReportStatus.FAILED.value,
            "error_message": str(e),
            "updated_at": datetime.now(UTC),
          }
        )
      )
    except Exception as update_error:
      logger.error(f"Failed to update report status to FAILED: {update_error}")


@lru_cache(maxsize=1)
def get_campaign_evaluator() -> EvalService:
  """Dependency function that creates a single, cached instance of the EvalService."""
  return EvalService(
    project_id=settings.PROJECT_ID,
    location=settings.LOCATION,
    model_name=settings.MODEL,
  )
