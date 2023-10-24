import ipaddress
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator


def check_public_url(url: str) -> str:
    """Basic SSRF guard: only http(s), and no obvious internal targets. A production version would also
    resolve the host and re-check the IP at request time (DNS can point a public name at 127.0.0.1)."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Use an http:// or https:// address.")
    host = parsed.hostname.lower()
    if host == "localhost" or host.endswith(".local") or host.endswith(".internal"):
        raise ValueError("Internal addresses cannot be monitored.")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return url
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
        raise ValueError("Internal addresses cannot be monitored.")
    return url


class MonitorIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=80)
    url: str = Field(max_length=500)
    interval_seconds: int = Field(60, ge=30, le=3600)
    timeout_seconds: int = Field(10, ge=1, le=30)
    keyword: str | None = Field(None, max_length=100)
    active: bool = True

    _url = field_validator("url")(check_public_url)


class MonitorPatch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str | None = Field(None, min_length=1, max_length=80)
    url: str | None = Field(None, max_length=500)
    interval_seconds: int | None = Field(None, ge=30, le=3600)
    timeout_seconds: int | None = Field(None, ge=1, le=30)
    keyword: str | None = Field(None, max_length=100)
    active: bool | None = None

    @field_validator("url")
    @classmethod
    def _url(cls, value: str | None) -> str | None:
        return check_public_url(value) if value is not None else None
