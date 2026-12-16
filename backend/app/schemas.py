from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field, StringConstraints

NonEmptyTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
NonEmptyGroupName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
NonEmptyUrl = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1024)]
TrimmedSubtitle = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
TrimmedIconValue = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]
TrimmedColor = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]
CardSize = Literal["1x1", "2x1", "1x2", "2x2"]

SettingValue = str | int | float | bool


class GroupCreate(BaseModel):
    name: NonEmptyGroupName
    sort_order: Optional[int] = None


class GroupUpdate(BaseModel):
    name: Optional[NonEmptyGroupName] = None
    sort_order: Optional[int] = None


class GroupOut(BaseModel):
    id: int
    name: str
    sort_order: int


class ItemCreate(BaseModel):
    group_id: Optional[int] = None
    title: NonEmptyTitle
    subtitle: TrimmedSubtitle = ""
    url: NonEmptyUrl
    icon_type: Literal["lucide", "local"] = "lucide"
    icon_value: TrimmedIconValue = "Globe"
    icon_color: TrimmedColor = "#3B82F6"
    size: CardSize = "1x1"
    sort_order: Optional[int] = None
    check_status: int = Field(default=1, ge=0, le=1)
    open_in_new_tab: int = Field(default=1, ge=0, le=1)


class ItemUpdate(BaseModel):
    group_id: Optional[int] = None
    title: Optional[NonEmptyTitle] = None
    subtitle: Optional[TrimmedSubtitle] = None
    url: Optional[NonEmptyUrl] = None
    icon_type: Optional[Literal["lucide", "local"]] = None
    icon_value: Optional[TrimmedIconValue] = None
    icon_color: Optional[TrimmedColor] = None
    size: Optional[CardSize] = None
    sort_order: Optional[int] = None
    check_status: Optional[int] = Field(None, ge=0, le=1)
    open_in_new_tab: Optional[int] = Field(None, ge=0, le=1)


class ItemOut(BaseModel):
    id: int
    group_id: Optional[int]
    title: str
    subtitle: str
    url: str
    icon_type: str
    icon_value: str
    icon_color: str
    size: str
    sort_order: int
    check_status: int
    open_in_new_tab: int


class ItemReorderEntry(BaseModel):
    id: int
    sort_order: int


class FetchIconRequest(BaseModel):
    url: NonEmptyUrl


class BackupGroup(BaseModel):
    id: int
    name: NonEmptyGroupName
    sort_order: int = 0


class BackupItem(BaseModel):
    id: Optional[int] = None
    group_id: Optional[int] = None
    title: NonEmptyTitle
    subtitle: TrimmedSubtitle = ""
    url: NonEmptyUrl
    icon_type: Literal["lucide", "local"] = "lucide"
    icon_value: TrimmedIconValue = "Globe"
    icon_color: TrimmedColor = "#3B82F6"
    size: CardSize = "1x1"
    sort_order: int = 0
    check_status: int = Field(default=1, ge=0, le=1)
    open_in_new_tab: int = Field(default=1, ge=0, le=1)


class BackupPayload(BaseModel):
    version: int | str = 1
    groups: list[BackupGroup] = Field(default_factory=list)
    items: list[BackupItem] = Field(default_factory=list)
    settings: dict[str, SettingValue] = Field(default_factory=dict)
