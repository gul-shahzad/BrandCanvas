import logging
import uuid
from datetime import UTC, datetime
from functools import lru_cache

from fastapi import APIRouter, HTTPException, status, Depends

from backend.core.auth import get_current_user
from backend.core.config import settings
from backend.core.models import (
  Campaign,
  CampaignCreateRequest,
  CampaignStatus,
  CampaignUpdateRequest,
  CampaignStatusUpdateRequest,
  Report,
  ReportStatus,
)
from backend.core.storage import firestore_db

from .evaluator import CampaignEvaluator

logger = logging.getLogger(__name__)

router = APIRouter(
  prefix="/campaigns",
  tags=["campaigns"],
)

reports_router = APIRouter(
  prefix="/reports",
  tags=["reports"],
)


@router.get(
  "",
  status_code=status.HTTP_200_OK,
  response_model=list[Campaign],
)
async def list_campaigns(
  current_user: dict = Depends(get_current_user),
) -> list[Campaign]:
  """Lists all campaigns."""
  logger.info("Listing all campaigns")
  campaigns = []
  async for doc in firestore_db.collection("campaigns").stream():
    campaigns.append(Campaign(**doc.to_dict()))
  return campaigns


@router.get(
  "/{campaign_id}",
  status_code=status.HTTP_200_OK,
  response_model=Campaign,
)
async def get_campaign(
  campaign_id: str, current_user: dict = Depends(get_current_user)
) -> Campaign:
  """Retrieves a single campaign by ID."""
  logger.info(f"Retrieving campaign {campaign_id}")
  doc_ref = firestore_db.collection("campaigns").document(campaign_id)
  doc = await doc_ref.get()
  if not doc.exists:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found"
    )

  campaign = Campaign(**doc.to_dict())
  return campaign


@router.post(
  "",
  status_code=status.HTTP_201_CREATED,
  response_model=Campaign,
)
async def create_campaign(
  campaign_create: CampaignCreateRequest, current_user: dict = Depends(get_current_user)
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
    assets=campaign_create.assets,
    guidelines=campaign_create.guidelines,
    created_at=datetime.now(UTC),
    last_updated=datetime.now(UTC),
  )
  await (
    firestore_db.collection("campaigns")
    .document(campaign_id)
    .set(campaign.model_dump(mode="json"))
  )
  return campaign


@router.put(
  "/{campaign_id}",
  status_code=status.HTTP_200_OK,
  response_model=Campaign,
)
async def update_campaign(
  campaign_id: str,
  campaign_update: CampaignUpdateRequest,
  current_user: dict = Depends(get_current_user),
) -> Campaign:
  """Updates a campaign (e.g., add/remove assets)."""
  logger.info(f"Updating campaign {campaign_id}")
  doc_ref = firestore_db.collection("campaigns").document(campaign_id)
  doc = await doc_ref.get()
  if not doc.exists:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found"
    )

  current_campaign = Campaign(**doc.to_dict())
  update_data = campaign_update.model_dump(exclude_unset=True)

  # Handle asset assignment exclusivity
  if "assets" in update_data:
    new_assets = update_data["assets"]

    # Check if any of the new assets are already assigned to other campaigns
    for asset in new_assets:
      if asset.get("campaign_id") and asset["campaign_id"] != campaign_id:
        raise HTTPException(
          status_code=status.HTTP_400_BAD_REQUEST,
          detail=f"Asset {asset['id']} is already assigned to another campaign",
        )

    # Mark all assets with this campaign_id
    for asset in new_assets:
      asset["campaign_id"] = campaign_id

    # Clear campaign_id from assets that were removed
    current_asset_ids = (
      {a.id for a in current_campaign.assets} if current_campaign.assets else set()
    )
    new_asset_ids = {a["id"] for a in new_assets}
    removed_asset_ids = current_asset_ids - new_asset_ids

    # Update removed assets in the asset collection to clear their campaign_id
    for asset_id in removed_asset_ids:
      asset_doc_ref = firestore_db.collection("assets").document(asset_id)
      asset_doc = await asset_doc_ref.get()
      if asset_doc.exists:
        await asset_doc_ref.update({"campaign_id": None})

    # Update new/existing assets in the asset collection with campaign_id
    for asset_data in new_assets:
      asset_doc_ref = firestore_db.collection("assets").document(asset_data["id"])
      asset_doc = await asset_doc_ref.get()
      if asset_doc.exists:
        await asset_doc_ref.update({"campaign_id": campaign_id})

  update_data["campaign_version_id"] = str(uuid.uuid4())
  update_data["last_updated"] = datetime.now(UTC)
  await doc_ref.update(update_data)

  updated_doc = await doc_ref.get()
  return Campaign(**updated_doc.to_dict())


@router.post(
  "/{campaign_id}/evaluate",
  status_code=status.HTTP_202_ACCEPTED,
  response_model=Report,
)
async def evaluate_campaign(
  campaign_id: str, current_user: dict = Depends(get_current_user)
) -> Report:
  """Runs a brand alignment evaluation on a set of assets against a set of guidelines."""
  logger.info(f"Triggering evaluation for campaign {campaign_id}")
  doc_ref = firestore_db.collection("campaigns").document(campaign_id)
  doc = await doc_ref.get()
  if not doc.exists:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found"
    )

  campaign = Campaign(**doc.to_dict())
  campaign_eval_result = get_campaign_evaluator().evaluate(campaign=campaign)
  report_id = str(uuid.uuid4())
  report = Report(
    report_id=report_id, status=ReportStatus.PENDING, result=campaign_eval_result
  )
  await firestore_db.collection("reports").document(report_id).set(report.model_dump())

  return report


@reports_router.get(
  "/{report_id}",
  status_code=status.HTTP_200_OK,
  response_model=Report,
)
async def get_report(
  report_id: str, current_user: dict = Depends(get_current_user)
) -> Report:
  """Retrieves the evaluation report."""
  logger.info(f"Retrieving report {report_id}")
  doc_ref = firestore_db.collection("reports").document(report_id)
  doc = await doc_ref.get()
  if not doc.exists:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND, detail="Report not found"
    )

  report = Report(**doc.to_dict())
  return report


@router.patch(
  "/{campaign_id}/status",
  status_code=status.HTTP_200_OK,
  response_model=Campaign,
)
async def update_campaign_status(
  campaign_id: str,
  status_update: CampaignStatusUpdateRequest,
  current_user: dict = Depends(get_current_user),
) -> Campaign:
  """Updates the status of a campaign."""
  logger.info(
    f"Updating campaign {campaign_id} status to {status_update.campaign_status}"
  )
  doc_ref = firestore_db.collection("campaigns").document(campaign_id)
  doc = await doc_ref.get()
  if not doc.exists:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found"
    )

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
  return Campaign(**updated_doc.to_dict())


@router.delete(
  "/{campaign_id}",
  status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_campaign(
  campaign_id: str, current_user: dict = Depends(get_current_user)
) -> None:
  """Deletes a campaign and clears campaign_id from associated assets."""
  logger.info(f"Deleting campaign {campaign_id}")
  doc_ref = firestore_db.collection("campaigns").document(campaign_id)
  doc = await doc_ref.get()
  if not doc.exists:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found"
    )

  campaign = Campaign(**doc.to_dict())

  # Clear campaign_id from all associated assets
  if campaign.assets:
    for asset in campaign.assets:
      asset_doc_ref = firestore_db.collection("assets").document(asset.id)
      asset_doc = await asset_doc_ref.get()
      if asset_doc.exists:
        await asset_doc_ref.update({"campaign_id": None})
        logger.info(f"Cleared campaign_id from asset {asset.id}")

  # Delete the campaign document
  await doc_ref.delete()
  logger.info(f"Campaign {campaign_id} deleted successfully")
  return


@lru_cache
def get_campaign_evaluator() -> CampaignEvaluator:
  """Dependency function that creates a single, cached instance of the CampaignEvaluator."""
  return CampaignEvaluator(
    project_id=settings.PROJECT_ID,
    location=settings.LOCATION,
    model_name=settings.MODEL,
  )
