import ipaddress
import json
import re
from typing import Annotated, Literal, Optional
from urllib.parse import urlparse

from pydantic import BaseModel, Field, StringConstraints, model_validator

NonEmptyTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
NonEmptyGroupName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
NonEmptyUrl = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1024)]
OptionalUrl = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1024)]
TrimmedSubtitle = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
TrimmedIconValue = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]
TrimmedColor = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]
CardSize = Literal["1x1", "2x1", "1x2", "2x2", "5x1"]
SERVICE_CARD_SIZES = ("1x1", "2x1", "1x2", "2x2")
WIDGET_CARD_SIZES = ("1x2", "5x1")
CardType = Literal["service", "widget_stats"]

SettingValue = str | int | float | bool


def validate_http_url(raw_url: str, field_label: str = "访问地址") -> str:
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw_url):
        raise ValueError(f"{field_label}包含非法控制字符")
    parsed = urlparse(raw_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        raise ValueError(f"{field_label}仅支持有效的 http:// 或 https:// 链接")
    return raw_url


def validate_local_icon_value(raw_value: str) -> str:
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw_value):
        raise ValueError("本地图标地址包含非法控制字符")
    if raw_value.startswith("/") and not raw_value.startswith(("//", "/\\")):
        return raw_value
    return validate_http_url(raw_value, "本地图标地址")


HOST_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$")


def normalize_host_input(raw_host: str, field_label: str = "主机地址") -> str:
    trimmed = raw_host.strip()
    if not trimmed:
        return ""
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in trimmed):
        raise ValueError(f"{field_label}包含非法控制字符")

    candidate = trimmed
    if "://" not in candidate:
        if not candidate.startswith("[") and candidate.count(":") >= 2:
            candidate = f"http://[{candidate}]"
        else:
            candidate = f"http://{candidate}"

    try:
        parsed = urlparse(candidate)
        host = (parsed.hostname or "").strip().lower()
    except ValueError as exc:
        raise ValueError(f"{field_label}格式无效，请填写有效的 IP 或域名") from exc

    if not host or any(ch.isspace() for ch in host):
        raise ValueError(f"{field_label}格式无效，请填写有效的 IP 或域名")

    try:
        ipaddress.ip_address(host)
        return host
    except ValueError:
        pass

    if ".." in host or not HOST_LABEL_RE.match(host):
        raise ValueError(f"{field_label}格式无效，请填写有效的 IP 或域名")
    return host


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


class GroupReorderEntry(BaseModel):
    id: int
    sort_order: int


class ItemCreate(BaseModel):
    group_id: Optional[int] = None
    title: NonEmptyTitle
    subtitle: TrimmedSubtitle = ""
    url: OptionalUrl = ""
    alt_url: OptionalUrl = ""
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
            if self.size not in SERVICE_CARD_SIZES:
                raise ValueError("服务卡片仅支持 1x1 / 2x1 / 1x2 / 2x2 尺寸")
            if not self.url:
                raise ValueError("服务卡片的访问地址不能为空")
            validate_http_url(self.url)
            if self.alt_url:
                validate_http_url(self.alt_url, "远程访问地址")
        else:
            if self.size not in WIDGET_CARD_SIZES:
                self.size = "1x2"
            if self.url:
                validate_http_url(self.url)
            if self.alt_url:
                validate_http_url(self.alt_url, "远程访问地址")
            self.alt_url = ""
            self.check_status = 0
        if self.icon_type == "local":
            validate_local_icon_value(self.icon_value)
        return self


class ItemUpdate(BaseModel):
    group_id: Optional[int] = None
    title: Optional[NonEmptyTitle] = None
    subtitle: Optional[TrimmedSubtitle] = None
    url: Optional[OptionalUrl] = None
    alt_url: Optional[OptionalUrl] = None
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
        if self.url is not None and self.url:
            validate_http_url(self.url)
        if self.alt_url is not None and self.alt_url:
            validate_http_url(self.alt_url, "远程访问地址")
        if self.card_type == "service":
            if self.url is not None and not self.url:
                raise ValueError("服务卡片的访问地址不能为空")
        elif self.card_type is not None:
            self.alt_url = ""
            self.check_status = 0
        if self.icon_type == "local" and self.icon_value is not None:
            validate_local_icon_value(self.icon_value)
        return self


class ItemOut(BaseModel):
    id: int
    group_id: Optional[int]
    title: str
    subtitle: str
    url: str = ""
    alt_url: str = ""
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
    group_id: Optional[int] = None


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
    alt_url: OptionalUrl = ""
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
            if normalized.get("alt_url") is None:
                normalized["alt_url"] = ""
            return normalized
        return data

    @model_validator(mode="after")
    def validate_card_type_rules(self) -> "BackupItem":
        if self.card_type == "service":
            if self.size not in SERVICE_CARD_SIZES:
                self.size = "1x1"
            if not self.url:
                raise ValueError("服务卡片的访问地址不能为空")
            validate_http_url(self.url)
            if self.alt_url:
                validate_http_url(self.alt_url, "远程访问地址")
        else:
            if self.size not in WIDGET_CARD_SIZES:
                self.size = "1x2"
            if self.url:
                validate_http_url(self.url)
            if self.alt_url:
                validate_http_url(self.alt_url, "远程访问地址")
            self.alt_url = ""
            self.check_status = 0
        if self.icon_type == "local":
            validate_local_icon_value(self.icon_value)
        return self


class BackupPayload(BaseModel):
    version: int | str = 1
    groups: list[BackupGroup] = Field(default_factory=list)
    items: list[BackupItem] = Field(default_factory=list)
    settings: dict[str, SettingValue] = Field(default_factory=dict)
