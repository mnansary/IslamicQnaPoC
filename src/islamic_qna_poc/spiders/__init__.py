"""Source spider registry."""

from __future__ import annotations

from islamic_qna_poc.core.parser import BaseSpider
from islamic_qna_poc.spiders.almohaweron import AlmohaweronSpider
from islamic_qna_poc.spiders.basaer import BasaerSpider
from islamic_qna_poc.spiders.callingchristians import CallingChristiansSpider
from islamic_qna_poc.spiders.calltomonotheism import CallToMonotheismSpider
from islamic_qna_poc.spiders.icraa import IcraaSpider
from islamic_qna_poc.spiders.sapience import SapienceSpider
from islamic_qna_poc.spiders.shamela import ShamelaSpider

REGISTRY: dict[str, type[BaseSpider]] = {
    "almohaweron": AlmohaweronSpider,
    "sapience": SapienceSpider,
    "basaer": BasaerSpider,
    "icraa": IcraaSpider,
    "callingchristians": CallingChristiansSpider,
    "calltomonotheism": CallToMonotheismSpider,
    "shamela_146418": ShamelaSpider,
    "shamela_21506": ShamelaSpider,
    "shamela_170": ShamelaSpider,
}

__all__ = [
    "REGISTRY",
    "AlmohaweronSpider",
    "BasaerSpider",
    "CallingChristiansSpider",
    "CallToMonotheismSpider",
    "IcraaSpider",
    "SapienceSpider",
    "ShamelaSpider",
]
