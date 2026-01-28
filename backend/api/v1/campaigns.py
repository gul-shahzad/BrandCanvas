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
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.auth import get_current_user_multi
from backend.core.config import settings
from backend.core.database import AsyncSessionLocal, get_db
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
from backend.core.repositories import (
  AssetGroupRepository,
  CampaignRepository,
  ReportRepository,
)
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


async def _populate_campaign_assets(campaign: Campaign, db: AsyncSession, with_signed_urls: bool = True) -> None:
  """Populate campaign with full asset data from asset_ids."""
  if campaign.asset_ids:
    populated_assets = []
    asset_repo = AssetGroupRepository(db)
    for asset_id in campaign.asset_ids:
      if with_signed_urls:
        asset = await asset_repo.get_with_urls(asset_id)
      else:
        # Use simple get() to avoid expensive IAM calls for signed URLs
        asset = await asset_repo.get(asset_id)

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
  db: AsyncSession = Depends(get_db),
) -> list[Campaign]:
  """Lists all campaigns."""
  logger.info("Listing all campaigns")
  campaign_repo = CampaignRepository(db)
  campaigns = await campaign_repo.list()

  for campaign in campaigns:
    # Populate assets from asset_ids
    await _populate_campaign_assets(campaign, db)

  return campaigns


@router.get(
  "/{campaign_id}",
  status_code=status.HTTP_200_OK,
  response_model=Campaign,
)
async def get_campaign(
  campaign_id: str,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
) -> Campaign:
  """Retrieves a single campaign by ID."""
  logger.info(f"Retrieving campaign {campaign_id}")
  campaign_repo = CampaignRepository(db)
  campaign = await campaign_repo.get(campaign_id)

  if not campaign:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")

  # Populate assets from asset_ids
  await _populate_campaign_assets(campaign, db)

  return campaign


@router.post(
  "",
  status_code=status.HTTP_201_CREATED,
  response_model=Campaign,
)
async def create_campaign(
  campaign_create: CampaignCreateRequest,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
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

  campaign_repo = CampaignRepository(db)
  await campaign_repo.create(campaign)

  # Populate assets for the response
  await _populate_campaign_assets(campaign, db)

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
  db: AsyncSession = Depends(get_db),
) -> Campaign:
  """Updates a campaign (e.g., add/remove assets)."""
  logger.info(f"Updating campaign {campaign_id}")
  campaign_repo = CampaignRepository(db)
  asset_repo = AssetGroupRepository(db)

  current_campaign = await campaign_repo.get(campaign_id)
  if not current_campaign:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")

  # Update simple fields
  if campaign_update.name is not None:
    current_campaign.name = campaign_update.name
  if campaign_update.description is not None:
    current_campaign.description = campaign_update.description
  if campaign_update.additional_guidance is not None:
    current_campaign.additional_guidance = campaign_update.additional_guidance
  if campaign_update.guidelines is not None:
    current_campaign.guidelines = campaign_update.guidelines

  # Handle asset_ids updates
  if campaign_update.asset_ids is not None:
    new_asset_ids = campaign_update.asset_ids

    # Clear campaign_id from assets that were removed
    current_asset_ids = set(current_campaign.asset_ids)
    new_asset_ids_set = set(new_asset_ids)
    removed_asset_ids = current_asset_ids - new_asset_ids_set

    # Update removed assets to clear their campaign_id
    for asset_id in removed_asset_ids:
      asset = await asset_repo.get(asset_id)
      if asset:
        asset.campaign_id = None
        await asset_repo.update(asset)

    # Update new/existing assets with campaign_id
    for asset_id in new_asset_ids:
      asset = await asset_repo.get(asset_id)
      if asset:
        # Check if asset is already assigned to another campaign
        if asset.campaign_id and asset.campaign_id != campaign_id:
          raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Asset {asset_id} is already assigned to another campaign",
          )
        asset.campaign_id = campaign_id
        await asset_repo.update(asset)

    current_campaign.asset_ids = new_asset_ids

  current_campaign.campaign_version_id = str(uuid.uuid4())
  current_campaign.last_updated = datetime.now(UTC)

  await campaign_repo.update(current_campaign)

  # Populate assets for the response
  await _populate_campaign_assets(current_campaign, db)

  return current_campaign


@router.post(
  "/{campaign_id}/evaluate",
  status_code=status.HTTP_202_ACCEPTED,
  response_model=Report,
)
async def evaluate_campaign(
  campaign_id: str,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
) -> Report:
  """Starts an asynchronous brand alignment evaluation on a set of assets against guidelines."""
  logger.info(f"Triggering evaluation for campaign {campaign_id}")
  campaign_repo = CampaignRepository(db)
  report_repo = ReportRepository(db)

  campaign = await campaign_repo.get(campaign_id)
  if not campaign:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")

  # Populate assets before validation
  # Optimization: Don't generate signed URLs for internal evaluation logic
  await _populate_campaign_assets(campaign, db, with_signed_urls=False)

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
  await report_repo.create(report)

  # Start evaluation task in the background using asyncio.create_task
  # This runs truly asynchronously without blocking the server
  asyncio.create_task(run_evaluation_async(report_id, campaign))

  return report


@reports_router.get(
  "/{report_id}",
  status_code=status.HTTP_200_OK,
  response_model=Report,
)
async def get_report(
  report_id: str,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
) -> Report:
  """Retrieves the evaluation report."""
  logger.info(f"Retrieving report {report_id}")
  report_repo = ReportRepository(db)
  report = await report_repo.get(report_id)

  if not report:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

  return report


@router.get(
  "/{campaign_id}/reports",
  status_code=status.HTTP_200_OK,
  response_model=list[Report],
)
async def list_campaign_reports(
  campaign_id: str,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
) -> list[Report]:
  """Lists all evaluation reports for a campaign."""
  logger.info(f"Listing reports for campaign {campaign_id}")
  report_repo = ReportRepository(db)
  return await report_repo.get_by_campaign(campaign_id)


@router.patch(
  "/{campaign_id}/status",
  status_code=status.HTTP_200_OK,
  response_model=Campaign,
)
async def update_campaign_status(
  campaign_id: str,
  status_update: CampaignStatusUpdateRequest,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
) -> Campaign:
  """Updates the status of a campaign."""
  logger.info(f"Updating campaign {campaign_id} status to {status_update.campaign_status}")
  campaign_repo = CampaignRepository(db)

  campaign = await campaign_repo.get(campaign_id)
  if not campaign:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")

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

  campaign.campaign_status = new_status
  campaign.campaign_version_id = str(uuid.uuid4())
  campaign.last_updated = datetime.now(UTC)

  await campaign_repo.update(campaign)

  # Populate assets for the response
  await _populate_campaign_assets(campaign, db)

  return campaign


@router.delete(
  "/{campaign_id}",
  status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_campaign(
  campaign_id: str,
  current_user: dict = Depends(get_current_user_multi),
  db: AsyncSession = Depends(get_db),
) -> None:
  """Deletes a campaign and clears campaign_id from associated assets."""
  logger.info(f"Deleting campaign {campaign_id}")
  campaign_repo = CampaignRepository(db)
  asset_repo = AssetGroupRepository(db)

  campaign = await campaign_repo.get(campaign_id)
  if not campaign:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")

  # Clear campaign_id from all associated assets
  if campaign.asset_ids:
    for asset_id in campaign.asset_ids:
      asset = await asset_repo.get(asset_id)
      if asset:
        asset.campaign_id = None
        await asset_repo.update(asset)
        logger.info(f"Cleared campaign_id from asset {asset_id}")

  # Delete the campaign document
  await campaign_repo.delete(campaign_id)
  logger.info(f"Campaign {campaign_id} deleted successfully")
  return


async def run_evaluation_async(report_id: str, campaign: Campaign) -> None:
  """Run campaign evaluation asynchronously and update report status."""
  logger.info(f"Starting async evaluation for report {report_id}")

  # Add a small delay to ensure the transaction that created the report is fully committed
  # and visible to the new session, preventing race conditions.
  await asyncio.sleep(1)

  try:
    # Use a session only if DATABASE_TYPE is postgres
    session = None
    if settings.DATABASE_TYPE == "postgres":
      session = AsyncSessionLocal()

    try:
      report_repo = ReportRepository(session)
      asset_repo = AssetGroupRepository(session)

      # Get latest report state
      report = await report_repo.get(report_id)
      if not report:
        logger.error(f"Report {report_id} not found during async execution")
        return

      # Update status to IN_PROGRESS
      report.status = ReportStatus.IN_PROGRESS
      report.current_step = "Starting evaluation..."
      report.updated_at = datetime.now(UTC)
      await report_repo.update(report)

      # Get evaluator instance and event loop
      evaluator = get_campaign_evaluator()

      # Custom evaluate method with progress updates
      all_asset_evaluations = []
      total_assets = len(campaign.assets)

      for idx, asset_group in enumerate(campaign.assets):
        asset_version = asset_group.active_version

        # Update progress for each asset
        current_progress = int((idx / total_assets) * 100)
        report.progress = current_progress
        report.current_step = f"Evaluating asset {idx + 1} of {total_assets}: {asset_group.name}"
        report.completed_assets = idx
        report.updated_at = datetime.now(UTC)
        await report_repo.update(report)

        try:
          asset_evaluation = await evaluator.evaluate_asset(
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
        report.status = ReportStatus.COMPLETED
        report.progress = 100
        report.current_step = "Evaluation completed"
        report.completed_assets = total_assets
        report.result = campaign_eval_result
        report.updated_at = datetime.now(UTC)
        await report_repo.update(report)

        # Update individual asset groups with their evaluation scores
        try:
          logger.info(f"Updating {len(all_asset_evaluations)} asset groups with evaluation scores")
          for asset_eval in all_asset_evaluations:
            asset = await asset_repo.get(asset_eval.asset_id)
            if asset:
              asset.evaluation_score = asset_eval
              asset.last_updated = datetime.now(UTC)
              await asset_repo.update(asset)
              logger.info(f"Updated asset {asset_eval.asset_id} with evaluation score")
        except Exception as e:
          logger.error(f"Failed to update asset evaluations: {e}")
          # Don't fail the whole evaluation if asset updates fail

        logger.info(f"Evaluation completed for report {report_id}")
      else:
        # No successful evaluations
        report.status = ReportStatus.FAILED
        report.error_message = "No assets could be evaluated successfully"
        report.updated_at = datetime.now(UTC)
        await report_repo.update(report)

    except Exception as e:
      logger.error(f"Error during async evaluation for report {report_id}: {e}", exc_info=True)
      try:
        # Re-initialize repos in case of failure
        report_repo = ReportRepository(session)
        report = await report_repo.get(report_id)
        if report:
          report.status = ReportStatus.FAILED
          report.error_message = str(e)
          report.updated_at = datetime.now(UTC)
          await report_repo.update(report)
      except Exception as update_error:
        logger.error(f"Failed to update report status to FAILED: {update_error}")
    finally:
      if session:
        await session.close()

  except Exception as critical_error:
    # This catches errors that occur outside the inner try block
    logger.critical(f"Critical error in run_evaluation_async wrapper: {critical_error}", exc_info=True)
    try:
      # Attempt to report the failure without a session (works for Firestore)
      # or with a fresh session if postgres
      error_session = None
      if settings.DATABASE_TYPE == "postgres":
        error_session = AsyncSessionLocal()

      try:
        error_repo = ReportRepository(error_session)
        report = await error_repo.get(report_id)
        if report:
          report.status = ReportStatus.FAILED
          report.error_message = f"System Error: {str(critical_error)}"
          report.updated_at = datetime.now(UTC)
          await report_repo.update(report)
      finally:
        if error_session:
          await error_session.close()
    except Exception as final_error:
      logger.critical(f"Failed to report critical error to DB: {final_error}")


@lru_cache(maxsize=1)
def get_campaign_evaluator() -> EvalService:
  """Dependency function that creates a single, cached instance of the EvalService."""
  return EvalService(
    project_id=settings.PROJECT_ID,
    location=settings.LOCATION,
    model_name=settings.MODEL,
  )
