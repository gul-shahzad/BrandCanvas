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

from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
  pass


class AssetGroupTable(Base):
  __tablename__ = "asset_groups"

  id: Mapped[str] = mapped_column(String, primary_key=True)
  created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
  updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
  data: Mapped[dict] = mapped_column(JSONB)


class CampaignTable(Base):
  __tablename__ = "campaigns"

  id: Mapped[str] = mapped_column(String, primary_key=True)
  status: Mapped[str] = mapped_column(String, index=True)  # DRAFT, APPROVED, etc.
  created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
  updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
  data: Mapped[dict] = mapped_column(JSONB)


class GuidelineTable(Base):
  __tablename__ = "guidelines"

  id: Mapped[str] = mapped_column(String, primary_key=True)
  status: Mapped[str] = mapped_column(String, index=True)  # PENDING, COMPLETED
  created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
  updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
  data: Mapped[dict] = mapped_column(JSONB)


class ReportTable(Base):
  __tablename__ = "reports"

  id: Mapped[str] = mapped_column(String, primary_key=True)
  campaign_id: Mapped[str] = mapped_column(String, index=True)
  status: Mapped[str] = mapped_column(String, index=True)
  created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
  updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
  data: Mapped[dict] = mapped_column(JSONB)


class FeedbackTable(Base):
  __tablename__ = "feedback"

  id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
  created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
  data: Mapped[dict] = mapped_column(JSONB)


class GeneratedRubricTable(Base):
  __tablename__ = "generated_rubrics"

  id: Mapped[str] = mapped_column(String, primary_key=True)  # This is the cache_key
  created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
  data: Mapped[dict] = mapped_column(JSONB)
