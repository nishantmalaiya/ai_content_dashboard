from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Any

import jinja2


class BaseTemplate(ABC):
    def __init__(self) -> None:
        self.env = jinja2.Environment(trim_blocks=True, lstrip_blocks=True)

    @abstractmethod
    def template_string(self) -> str:
        ...

    @abstractmethod
    def template_type(self) -> str:
        ...

    def render(self, data: dict[str, Any]) -> str:
        template = self.env.from_string(self.template_string())
        return template.render(**data)

    def validate(self, data: dict[str, Any]) -> list[str]:
        return []

    def fill_sample(self) -> dict[str, Any]:
        return {}
