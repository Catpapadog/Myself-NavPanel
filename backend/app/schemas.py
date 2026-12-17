import json
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field, StringConstraints, model_validator

NonEmptyTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
NonEmptyGroupName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
NonEmptyUrl = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1024)]
OptionalUrl = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1024)]
TrimmedSubtitle = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
TrimmedIconValue = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]
TrimmedColor = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]
CardSize = Literal["1x1", "2x1", "1x2", "2x2"]
CardType = Literal["service", "widget_stats"]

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
    url: OptionalUrl = ""
    icon_type: Literal["lucide", "local"] = "lucide"
    icon_value: TrimmedIconValue = "Globe"
    icon_color: TrimmedColor = "#3B82F6"
    size: CardSize = "1x1"
    sort_order: Optional[int] = None
    check_status: int = Field(default=1, ge=0, le=1)
    open_in_new_tab: int = Field(default=1, ge=0, le=1)
    card_type: CardType = "service"
    widget_config: str = "{}"

    @model_validator(mode="after")
    def validate_card_type_rules(self) -> "ItemCreate":
        if self.card_type == "service":
            if not self.url:
                raise ValueError("服务卡片的访问地址不能为空")
        else:
            self.check_status = 0
        return self


class ItemUpdate(BaseModel):
    group_id: Optional[int] = None
    title: Optional[NonEmptyTitle] = None
    subtitle: Optional[TrimmedSubtitle] = None
    url: Optional[OptionalUrl] = None
    icon_type: Optional[Literal["lucide", "local"]] = None
    icon_value: Optional[TrimmedIconValue] = None
    icon_color: Optional[TrimmedColor] = None
    size: Optional[CardSize] = None
    sort_order: Optional[int] = None
    check_status: Optional[int] = Field(None, ge=0, le=1)
    open_in_new_tab: Optional[int] = Field(None, ge=0, le=1)
    card_type: Optional[CardType] = None
    widget_config: Optional[str] = None

    @model_validator(mode="after")
    def validate_card_type_rules(self) -> "ItemUpdate":
        if self.card_type == "service":
            if self.url is not None and not self.url:
                raise ValueError("服务卡片的访问地址不能为空")
        elif self.card_type is not None:
            self.check_status = 0
        return self


class ItemOut(BaseModel):
    id: int
    group_id: Optional[int]
    title: str
    subtitle: str
    url: str = ""
    icon_type: str
    icon_value: str
    icon_color: str
    size: str
    sort_order: int
    check_status: int
    open_in_new_tab: int
    card_type: CardType = "service"
    widget_config: str = "{}"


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
    url: OptionalUrl = ""
    icon_type: Literal["lucide", "local"] = "lucide"
    icon_value: TrimmedIconValue = "Globe"
    icon_color: TrimmedColor = "#3B82F6"
    size: CardSize = "1x1"
    sort_order: int = 0
    check_status: int = Field(default=1, ge=0, le=1)
    open_in_new_tab: int = Field(default=1, ge=0, le=1)
    card_type: CardType = "service"
    widget_config: str = "{}"

    @model_validator(mode="before")
    @classmethod
    def normalize_legacy_defaults(cls, data):
        if isinstance(data, dict):
            normalized = dict(data)
            if normalized.get("card_type") is None:
                normalized["card_type"] = "service"
            if normalized.get("widget_config") is None:
                normalized["widget_config"] = "{}"
            elif isinstance(normalized.get("widget_config"), dict):
                normalized["widget_config"] = json.dumps(
                    normalized["widget_config"], ensure_ascii=False
                )
            if normalized.get("url") is None:
                normalized["url"] = ""
            return normalized
        return data

    @model_validator(mode="after")
    def validate_card_type_rules(self) -> "BackupItem":
        if self.card_type == "service":
            if not self.url:
                raise ValueError("服务卡片的访问地址不能为空")
        else:
            self.check_status = 0
        return self


class BackupPayload(BaseModel):
    version: int | str = 1
    groups: list[BackupGroup] = Field(default_factory=list)
    items: list[BackupItem] = Field(default_factory=list)
    settings: dict[str, SettingValue] = Field(default_factory=dict)
