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

from datetime import UTC, datetime
from typing import TypeVar

from pydantic import BaseModel
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import settings
from backend.core.database import get_firestore_db
from backend.core.models import (
  AssetGroup,
  Campaign,
  Feedback,
  Guideline,
  Report,
)
from backend.core.tables import (
  AssetGroupTable,
  CampaignTable,
  FeedbackTable,
  GuidelineTable,
  ReportTable,
)

ModelType = TypeVar("ModelType", bound=BaseModel)
TableType = TypeVar("TableType")

# --- SQL Implementation ---


class SQLBaseRepository[ModelType: BaseModel, TableType]:
  def __init__(self, session: AsyncSession, model_cls: type[ModelType], table_cls: type[TableType]):
    self.session = session
    self.model_cls = model_cls
    self.table_cls = table_cls

  async def get(self, id: str) -> ModelType | None:
    stmt = select(self.table_cls).where(self.table_cls.id == id)
    result = await self.session.execute(stmt)
    obj = result.scalar_one_or_none()
    if not obj:
      return None
    return self.model_cls.model_validate(obj.data)

  async def list(self) -> list[ModelType]:
    stmt = select(self.table_cls).order_by(self.table_cls.created_at.desc())
    result = await self.session.execute(stmt)
    return [self.model_cls.model_validate(obj.data) for obj in result.scalars().all()]

  async def create(self, model: ModelType, id_field: str = "id", **kwargs) -> ModelType:
    data = model.model_dump(mode="json")
    now = datetime.now(UTC)

    # Helper to safely get ID depending on model structure
    obj_id = getattr(model, id_field, None)
    if not obj_id:
      if hasattr(model, "guideline_id"):
        obj_id = model.guideline_id
      elif hasattr(model, "campaign_id"):
        obj_id = model.campaign_id
      elif hasattr(model, "report_id"):
        obj_id = model.report_id

    db_obj = self.table_cls(
      id=obj_id,
      created_at=getattr(model, "created_at", now),
      updated_at=getattr(model, "last_updated", getattr(model, "updated_at", now)),
      data=data,
      **kwargs,
    )
    self.session.add(db_obj)
    await self.session.commit()
    return model

  async def update(self, model: ModelType, id_field: str = "id", **kwargs) -> ModelType:
    data = model.model_dump(mode="json")
    obj_id = getattr(model, id_field, None)
    if not obj_id:
      if hasattr(model, "guideline_id"):
        obj_id = model.guideline_id
      elif hasattr(model, "campaign_id"):
        obj_id = model.campaign_id
      elif hasattr(model, "report_id"):
        obj_id = model.report_id

    stmt = (
      update(self.table_cls)
      .where(self.table_cls.id == obj_id)
      .values(updated_at=datetime.now(UTC), data=data, **kwargs)
    )
    await self.session.execute(stmt)
    await self.session.commit()
    return model

  async def delete(self, id: str):
    stmt = delete(self.table_cls).where(self.table_cls.id == id)
    await self.session.execute(stmt)
    await self.session.commit()


# --- Firestore Implementation ---


class FirestoreBaseRepository[ModelType: BaseModel]:
  def __init__(self, collection_name: str, model_cls: type[ModelType]):
    self.db = get_firestore_db()
    self.collection_name = collection_name
    self.model_cls = model_cls

  async def get(self, id: str) -> ModelType | None:
    doc = await self.db.collection(self.collection_name).document(id).get()
    if not doc.exists:
      return None
    return self.model_cls.model_validate(doc.to_dict())

  async def list(self) -> list[ModelType]:
    docs = self.db.collection(self.collection_name).order_by("created_at", direction="DESCENDING").stream()
    return [self.model_cls.model_validate(doc.to_dict()) async for doc in docs]

  async def create(self, model: ModelType, id_field: str = "id", **kwargs) -> ModelType:
    obj_id = getattr(model, id_field, None)
    if not obj_id:
      if hasattr(model, "guideline_id"):
        obj_id = model.guideline_id
      elif hasattr(model, "campaign_id"):
        obj_id = model.campaign_id
      elif hasattr(model, "report_id"):
        obj_id = model.report_id

    if obj_id:
      await self.db.collection(self.collection_name).document(obj_id).set(model.model_dump(mode="json"))
    else:
      # Auto-id
      await self.db.collection(self.collection_name).add(model.model_dump(mode="json"))
    return model

  async def update(self, model: ModelType, id_field: str = "id", **kwargs) -> ModelType:
    obj_id = getattr(model, id_field, None)
    if not obj_id:
      if hasattr(model, "guideline_id"):
        obj_id = model.guideline_id
      elif hasattr(model, "campaign_id"):
        obj_id = model.campaign_id
      elif hasattr(model, "report_id"):
        obj_id = model.report_id

    await self.db.collection(self.collection_name).document(obj_id).set(model.model_dump(mode="json"))
    return model

  async def delete(self, id: str):
    await self.db.collection(self.collection_name).document(id).delete()


# --- Concrete Repositories ---


class AssetGroupRepository:
  def __new__(cls, session: AsyncSession | None = None):
    if settings.DATABASE_TYPE == "postgres":
      return SQLAssetGroupRepository(session)
    return FirestoreAssetGroupRepository()


class SQLAssetGroupRepository(SQLBaseRepository[AssetGroup, AssetGroupTable]):
  def __init__(self, session: AsyncSession):
    super().__init__(session, AssetGroup, AssetGroupTable)

  async def get_with_urls(self, id: str) -> AssetGroup | None:
    asset_group = await self.get(id)
    if not asset_group:
      return None
    from backend.core.storage import get_signed_url

    for version in asset_group.versions:
      version.url = get_signed_url(version.gcs_path)
      version.thumbnail_url = get_signed_url(version.thumbnail_gcs_path) if version.thumbnail_gcs_path else version.url
    if asset_group.active_version:
      for v in asset_group.versions:
        if v.id == asset_group.active_version.id:
          asset_group.active_version.url = v.url
          asset_group.active_version.thumbnail_url = v.thumbnail_url
          break
    return asset_group

  async def list_with_urls(self) -> list[AssetGroup]:
    asset_groups = await self.list()
    from backend.core.storage import get_signed_url

    for ag in asset_groups:
      if ag.active_version:
        ag.active_version.url = get_signed_url(ag.active_version.gcs_path)
        ag.active_version.thumbnail_url = (
          get_signed_url(ag.active_version.thumbnail_gcs_path)
          if ag.active_version.thumbnail_gcs_path
          else ag.active_version.url
        )
      for version in ag.versions:
        if ag.active_version and version.id == ag.active_version.id:
          version.url, version.thumbnail_url = ag.active_version.url, ag.active_version.thumbnail_url
          continue
        version.url = version.thumbnail_url = ""
    return asset_groups


class FirestoreAssetGroupRepository(FirestoreBaseRepository[AssetGroup]):
  def __init__(self, *args, **kwargs):
    super().__init__("asset_groups", AssetGroup)

  async def get_with_urls(self, id: str) -> AssetGroup | None:
    asset_group = await self.get(id)
    if not asset_group:
      return None
    from backend.core.storage import get_signed_url

    for version in asset_group.versions:
      version.url = get_signed_url(version.gcs_path)
      version.thumbnail_url = get_signed_url(version.thumbnail_gcs_path) if version.thumbnail_gcs_path else version.url
    if asset_group.active_version:
      for v in asset_group.versions:
        if v.id == asset_group.active_version.id:
          asset_group.active_version.url, asset_group.active_version.thumbnail_url = v.url, v.thumbnail_url
          break
    return asset_group

  async def list_with_urls(self) -> list[AssetGroup]:
    asset_groups = await self.list()
    from backend.core.storage import get_signed_url

    for ag in asset_groups:
      if ag.active_version:
        ag.active_version.url = get_signed_url(ag.active_version.gcs_path)
        ag.active_version.thumbnail_url = (
          get_signed_url(ag.active_version.thumbnail_gcs_path)
          if ag.active_version.thumbnail_gcs_path
          else ag.active_version.url
        )
      for version in ag.versions:
        if ag.active_version and version.id == ag.active_version.id:
          version.url, version.thumbnail_url = ag.active_version.url, ag.active_version.thumbnail_url
          continue
        version.url = version.thumbnail_url = ""
    return asset_groups


class CampaignRepository:
  def __new__(cls, session: AsyncSession | None = None):
    if settings.DATABASE_TYPE == "postgres":
      return SQLCampaignRepository(session)
    return FirestoreCampaignRepository()


class SQLCampaignRepository(SQLBaseRepository[Campaign, CampaignTable]):
  def __init__(self, session: AsyncSession):
    super().__init__(session, Campaign, CampaignTable)

  async def create(self, campaign: Campaign) -> Campaign:
    return await super().create(campaign, id_field="campaign_id", status=campaign.campaign_status.value)

  async def update(self, campaign: Campaign) -> Campaign:
    return await super().update(campaign, id_field="campaign_id", status=campaign.campaign_status.value)


class FirestoreCampaignRepository(FirestoreBaseRepository[Campaign]):
  def __init__(self, *args, **kwargs):
    super().__init__("campaigns", Campaign)

  async def create(self, campaign: Campaign) -> Campaign:
    return await super().create(campaign, id_field="campaign_id")

  async def update(self, campaign: Campaign) -> Campaign:
    return await super().update(campaign, id_field="campaign_id")


class GuidelineRepository:
  def __new__(cls, session: AsyncSession | None = None):
    if settings.DATABASE_TYPE == "postgres":
      return SQLGuidelineRepository(session)
    return FirestoreGuidelineRepository()


class SQLGuidelineRepository(SQLBaseRepository[Guideline, GuidelineTable]):
  def __init__(self, session: AsyncSession):
    super().__init__(session, Guideline, GuidelineTable)

  async def create(self, guideline: Guideline) -> Guideline:
    return await super().create(guideline, id_field="guideline_id", status=guideline.status.value)

  async def update(self, guideline: Guideline) -> Guideline:
    return await super().update(guideline, id_field="guideline_id", status=guideline.status.value)


class FirestoreGuidelineRepository(FirestoreBaseRepository[Guideline]):
  def __init__(self, *args, **kwargs):
    super().__init__("guidelines", Guideline)

  async def create(self, guideline: Guideline) -> Guideline:
    return await super().create(guideline, id_field="guideline_id")

  async def update(self, guideline: Guideline) -> Guideline:
    return await super().update(guideline, id_field="guideline_id")


class ReportRepository:
  def __new__(cls, session: AsyncSession | None = None):
    if settings.DATABASE_TYPE == "postgres":
      return SQLReportRepository(session)
    return FirestoreReportRepository()


class SQLReportRepository(SQLBaseRepository[Report, ReportTable]):
  def __init__(self, session: AsyncSession):
    super().__init__(session, Report, ReportTable)

  async def create(self, report: Report) -> Report:
    return await super().create(
      report, id_field="report_id", status=report.status.value, campaign_id=report.campaign_id
    )

  async def update(self, report: Report) -> Report:
    return await super().update(report, id_field="report_id", status=report.status.value)

  async def get_by_campaign(self, campaign_id: str) -> list[Report]:
    stmt = (
      select(self.table_cls).where(self.table_cls.campaign_id == campaign_id).order_by(self.table_cls.created_at.desc())
    )
    result = await self.session.execute(stmt)
    return [self.model_cls.model_validate(obj.data) for obj in result.scalars().all()]


class FirestoreReportRepository(FirestoreBaseRepository[Report]):
  def __init__(self, *args, **kwargs):
    super().__init__("reports", Report)

  async def create(self, report: Report) -> Report:
    return await super().create(report, id_field="report_id")

  async def update(self, report: Report) -> Report:
    return await super().update(report, id_field="report_id")

  async def get_by_campaign(self, campaign_id: str) -> list[Report]:
    docs = self.db.collection(self.collection_name).where("campaign_id", "==", campaign_id).stream()
    return [self.model_cls.model_validate(doc.to_dict()) async for doc in docs]


class FeedbackRepository:
  def __new__(cls, session: AsyncSession | None = None):
    if settings.DATABASE_TYPE == "postgres":
      return SQLFeedbackRepository(session)
    return FirestoreFeedbackRepository()


class SQLFeedbackRepository(SQLBaseRepository[Feedback, FeedbackTable]):
  def __init__(self, session: AsyncSession):
    super().__init__(session, Feedback, FeedbackTable)

  async def create(self, feedback: Feedback) -> Feedback:
    db_obj = self.table_cls(created_at=feedback.created_at, data=feedback.model_dump(mode="json"))
    self.session.add(db_obj)
    await self.session.commit()
    return feedback


class FirestoreFeedbackRepository(FirestoreBaseRepository[Feedback]):
  def __init__(self, *args, **kwargs):
    super().__init__("feedback", Feedback)


class GeneratedRubricRepository:
  def __new__(cls, session: AsyncSession | None = None):
    if settings.DATABASE_TYPE == "postgres":
      return SQLGeneratedRubricRepository(session)

    return FirestoreGeneratedRubricRepository()


class SQLGeneratedRubricRepository:
  def __init__(self, session: AsyncSession):
    self.session = session

  async def get(self, id: str) -> dict | None:
    from backend.core.tables import GeneratedRubricTable

    stmt = select(GeneratedRubricTable).where(GeneratedRubricTable.id == id)
    result = await self.session.execute(stmt)
    obj = result.scalar_one_or_none()

    return obj.data if obj else None

  async def set(self, id: str, data: dict):
    from backend.core.tables import GeneratedRubricTable

    stmt = select(GeneratedRubricTable).where(GeneratedRubricTable.id == id)
    result = await self.session.execute(stmt)
    existing = result.scalar_one_or_none()

    if existing:
      existing.data = data
      existing.created_at = datetime.now(UTC)

    else:
      self.session.add(GeneratedRubricTable(id=id, created_at=datetime.now(UTC), data=data))

    await self.session.commit()


class FirestoreGeneratedRubricRepository:
  def __init__(self, *args, **kwargs):
    self.db = get_firestore_db()

  async def get(self, id: str) -> dict | None:
    doc = await self.db.collection("generated_rubrics").document(id).get()

    return doc.to_dict() if doc.exists else None

  async def set(self, id: str, data: dict):
    await self.db.collection("generated_rubrics").document(id).set(data)
