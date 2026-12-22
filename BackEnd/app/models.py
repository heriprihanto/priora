from datetime import datetime, timezone
from typing import Literal, Annotated
from decimal import Decimal
from pydantic import BaseModel, Field as PydanticField
from sqlalchemy import Column, JSON, UniqueConstraint
from sqlmodel import SQLModel, Field

Completeness = Literal['Belum diperiksa', 'Perlu dilengkapi', 'Lengkap']
Feasibility = Literal['Belum diperiksa', 'Perlu survei', 'Layak', 'Tidak layak']
Decision = Literal['Belum dibahas', 'Direkomendasikan', 'Cadangan', 'Dialihkan', 'Tidak dilanjutkan']
Category = Literal['Fisik', 'Non Fisik', 'Hibah', 'Lainnya']
UserRole = Literal['admin', 'bidang', 'kelurahan', 'kecamatan']
ValidationStatus = Literal['Belum divalidasi', 'Disetujui Kelurahan', 'Disetujui Kecamatan', 'Perlu perbaikan', 'Ditolak']

def now():
    return datetime.now(timezone.utc)

class User(SQLModel, table=True):
    __tablename__ = 'priora_users'
    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(index=True, unique=True, max_length=250)
    name: str = Field(default='', max_length=250)
    role: str = Field(default='bidang', index=True, max_length=32)
    district: str = Field(default='', max_length=150)
    village: str = Field(default='', max_length=150)
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=now)
    updated_at: datetime = Field(default_factory=now)

class Proposal(SQLModel, table=True):
    __tablename__ = 'priora_proposals'
    __table_args__ = (UniqueConstraint('year', 'source_id'),)
    id: int | None = Field(default=None, primary_key=True)
    source_id: str = Field(index=True)
    year: int = Field(index=True)
    submitted_date: str
    proposer: str
    dictionary: str
    description: str
    address: str
    district: str = Field(index=True)
    village: str = Field(index=True)
    opd: str = Field(default='', index=True)
    category: str = Field(index=True)
    source: dict = Field(default_factory=dict, exclude=True, sa_column=Column(JSON, nullable=False))
    completeness: str = 'Belum diperiksa'
    feasibility: str = 'Belum diperiksa'
    decision: str = 'Belum dibahas'
    validation_status: str = Field(default='Belum divalidasi', max_length=64)
    validation_notes: str = ''
    notes: str = ''
    evidence: str = ''
    scores: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    score: float | None = None
    cost: int | None = None
    beneficiaries: int | None = None
    version: int = 1
    updated_at: datetime = Field(default_factory=now)

class Audit(SQLModel, table=True):
    __tablename__ = 'priora_audits'
    id: int | None = Field(default=None, primary_key=True)
    proposal_id: int = Field(foreign_key='priora_proposals.id', index=True)
    actor: str
    action: str
    reason: str
    changes: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=now)

class CriteriaConfig(SQLModel, table=True):
    __tablename__ = 'priora_criteria_configs'
    year: int = Field(primary_key=True)
    version: int = 1
    items: list = Field(sa_column=Column(JSON, nullable=False))
    updated_at: datetime = Field(default_factory=now)

class CriteriaAudit(SQLModel, table=True):
    __tablename__ = 'priora_criteria_audits'
    id: int | None = Field(default=None, primary_key=True)
    year: int = Field(index=True)
    version: int
    actor: str
    reason: str
    before: list = Field(sa_column=Column(JSON, nullable=False))
    after: list = Field(sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=now)

class OPD(SQLModel, table=True):
    __tablename__ = 'opd'
    id: int | None = Field(default=None, primary_key=True)
    nama_opd: str = Field(index=True, unique=True, max_length=250)
    kode_opd: str = Field(default='', max_length=100)

class KategoriBelanja(SQLModel, table=True):
    __tablename__ = 'kategori_belanja'
    id: int | None = Field(default=None, primary_key=True)
    kategori: str = Field(index=True, unique=True, max_length=150)
    kelompok: str = Field(default='LAIN - LAIN', max_length=150)

class RincianAnggaran(SQLModel, table=True):
    __tablename__ = 'rincian_anggaran'
    id: int | None = Field(default=None, primary_key=True)
    opd_id: int = Field(foreign_key='opd.id', index=True)
    kategori_belanja_id: int = Field(foreign_key='kategori_belanja.id', index=True)
    uraian: str = Field(max_length=500, index=True)
    uraian_belanja: str = Field(default='', max_length=1000)
    nilai: int = Field(ge=0)
    tags: str = Field(default='', max_length=1000)
    tahun: int = Field(index=True)
    scores: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    score: float | None = None
    criteria_version: int = 1

ScoreValue = Annotated[int, PydanticField(strict=True, ge=0, le=5)]

class RincianAnggaranInput(BaseModel):
    opd_id: int = PydanticField(gt=0)
    kategori_belanja_id: int = PydanticField(gt=0)
    uraian: str = PydanticField(min_length=1, max_length=500)
    uraian_belanja: str = PydanticField(default='', max_length=1000)
    nilai: int = PydanticField(ge=0, le=10**15)
    tags: str = PydanticField(default='', max_length=1000)
    tahun: int = PydanticField(ge=2020, le=2100)
    scores: dict[str, ScoreValue | None] = PydanticField(default_factory=dict, max_length=50)
    criteria_version: int = PydanticField(default=1, ge=1)

class CriterionInput(BaseModel):
    key: str = PydanticField(pattern=r'^[a-z][a-z0-9_]{0,63}$')
    name: str = PydanticField(min_length=1, max_length=120)
    description: str = PydanticField(default='', max_length=1000)
    weight: Decimal = PydanticField(gt=0, le=100, max_digits=5, decimal_places=2)

class CriteriaUpdate(BaseModel):
    version: int = PydanticField(ge=1)
    items: list[CriterionInput] = PydanticField(min_length=1, max_length=50)
    reason: str = PydanticField(min_length=5, max_length=2000)

class Review(BaseModel):
    version: int = PydanticField(ge=1)
    opd: str = PydanticField(max_length=250)
    category: Category
    completeness: Completeness
    feasibility: Feasibility
    decision: Decision
    notes: str = PydanticField(default='', max_length=10000)
    evidence: str = PydanticField(default='', max_length=10000)
    criteria_version: int = PydanticField(ge=1)
    scores: dict[str, ScoreValue | None] = PydanticField(max_length=50)
    cost: int | None = PydanticField(default=None, ge=0, le=10**15)
    beneficiaries: int | None = PydanticField(default=None, ge=0, le=10**8)
    reason: str = PydanticField(min_length=5, max_length=2000)

class UserInput(BaseModel):
    email: str = PydanticField(min_length=5, max_length=250)
    name: str = PydanticField(default='', max_length=250)
    role: UserRole
    district: str = PydanticField(default='', max_length=150)
    village: str = PydanticField(default='', max_length=150)
    is_active: bool = True

class ProposalCreate(BaseModel):
    year: int = PydanticField(ge=2020, le=2100)
    proposer: str = PydanticField(min_length=2, max_length=250)
    dictionary: str = PydanticField(min_length=2, max_length=250)
    description: str = PydanticField(min_length=5, max_length=2000)
    address: str = PydanticField(min_length=3, max_length=500)
    district: str = PydanticField(min_length=2, max_length=150)
    village: str = PydanticField(default='', max_length=150)
    category: Category = 'Fisik'
    cost: int | None = PydanticField(default=None, ge=0, le=10**15)
    beneficiaries: int | None = PydanticField(default=None, ge=0, le=10**8)
    notes: str = PydanticField(default='', max_length=2000)

class ProposalValidation(BaseModel):
    version: int = PydanticField(ge=1)
    validation_status: ValidationStatus
    validation_notes: str = PydanticField(default='', max_length=2000)
    reason: str = PydanticField(min_length=5, max_length=2000)
