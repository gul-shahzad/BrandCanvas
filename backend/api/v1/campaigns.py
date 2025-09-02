import logging
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from backend.core.models import (
  AssetGroup,
  Campaign,
  CampaignStatus,
  Guideline,
  Report,
  ReportStatus,
)
from backend.core.storage import firestore_db

logger = logging.getLogger(__name__)

router = APIRouter(
  prefix="/campaigns",
  tags=["campaigns"],
)

reports_router = APIRouter(
  prefix="/reports",
  tags=["reports"],
)


class CampaignCreate(BaseModel):
  name: str
  description: str
  additional_guidance: str | None = None
  assets: list[AssetGroup] = []
  guidelines: list[Guideline] = []


class CampaignUpdate(BaseModel):
  name: str | None = None
  description: str | None = None
  additional_guidance: str | None = None
  assets: list[AssetGroup] | None = None
  guidelines: list[Guideline] | None = None


@router.get(
  "",
  status_code=status.HTTP_200_OK,
  response_model=list[Campaign],
)
async def list_campaigns() -> list[Campaign]:
  """Lists all campaigns."""
  logger.info("Listing all campaigns")
  campaigns = []
  async for doc in firestore_db.collection("campaigns").stream():
    campaigns.append(Campaign(**doc.to_dict()))
  return campaigns


@router.post(
  "",
  status_code=status.HTTP_201_CREATED,
  response_model=Campaign,
)
async def create_campaign(campaign_create: CampaignCreate) -> Campaign:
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
  campaign_id: str, campaign_update: CampaignUpdate
) -> Campaign:
  """Updates a campaign (e.g., add/remove assets)."""
  logger.info(f"Updating campaign {campaign_id}")
  doc_ref = firestore_db.collection("campaigns").document(campaign_id)
  doc = await doc_ref.get()
  if not doc.exists:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found"
    )

  update_data = campaign_update.model_dump(exclude_unset=True)
  update_data["campaign_version_id"] = str(uuid.uuid4())
  update_data["last_updated"] = datetime.now(UTC)
  await doc_ref.update(update_data)

  updated_doc = await doc_ref.get()
  return Campaign(**updated_doc.to_dict())


@router.post(
  "/{campaign_id}/evaluate",
  status_code=status.HTTP_202_ACCEPTED,
  response_model=dict[str, str],
)
async def evaluate_campaign(campaign_id: str) -> dict[str, str]:
  """
  Triggers the AI evaluation. This is an asynchronous call that creates a Report object.
  Returns a report_id that can be polled for status.
  """
  logger.info(f"Triggering evaluation for campaign {campaign_id}")
  doc_ref = firestore_db.collection("campaigns").document(campaign_id)
  doc = await doc_ref.get()
  if not doc.exists:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found"
    )

  campaign = Campaign(**doc.to_dict())
  campaign_eval_result = None  # CampaignEvaluator.evaluate(campaign=campaign)
  report_id = str(uuid.uuid4())
  report = Report(
    report_id=report_id, status=ReportStatus.PENDING, result=campaign_eval_result
  )
  await firestore_db.collection("reports").document(report_id).set(report.model_dump())

  return {"report_id": report_id}


@reports_router.get(
  "/{report_id}",
  status_code=status.HTTP_200_OK,
  response_model=Report,
)
async def get_report(report_id: str) -> Report:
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


@router.post(
  "/{campaign_id}/submit",
  status_code=status.HTTP_200_OK,
  response_model=Campaign,
)
async def submit_campaign(campaign_id: str) -> Campaign:
  """Submits a campaign for approval. Changes status to PENDING_APPROVAL."""
  logger.info(f"Submitting campaign {campaign_id} for approval")
  doc_ref = firestore_db.collection("campaigns").document(campaign_id)
  doc = await doc_ref.get()
  if not doc.exists:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found"
    )

  await doc_ref.update({"campaign_status": CampaignStatus.PENDING_APPROVAL.value})

  updated_doc = await doc_ref.get()
  return Campaign(**updated_doc.to_dict())
