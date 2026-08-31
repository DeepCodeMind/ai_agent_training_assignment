import jinja2
from typing import Optional

from storage.prompt_db import PromptStorage
from schemas.prompt import PromptTemplate, PromptTemplateCreate, PromptTemplateUpdate
from schemas.error import GatewayException
from core.logging import get_logger

logger = get_logger()


class PromptService:
    def __init__(self, storage: PromptStorage):
        self.storage = storage
        self.env = jinja2.Environment()

    async def init(self):
        await self.storage.init_db()

    async def create_template(self, create: PromptTemplateCreate) -> PromptTemplate:
        return await self.storage.create_version(create)

    async def update_template(
        self, name: str, update: PromptTemplateUpdate
    ) -> PromptTemplate:
        """更新模板自动创建新版本"""
        latest = await self.storage.get_latest(name)
        if not latest:
            raise GatewayException(
                status_code=404,
                message=f"Prompt template '{name}' not found",
                code="prompt_not_found",
                type="invalid_request_error",
            )

        new_template = update.template if update.template is not None else latest.template
        new_variables = update.variables if update.variables is not None else latest.variables

        return await self.storage.create_version(
            PromptTemplateCreate(
                name=name,
                template=new_template,
                variables=new_variables,
            )
        )

    async def get_latest(self, name: str) -> Optional[PromptTemplate]:
        return await self.storage.get_latest(name)

    async def get_by_version(self, name: str, version: int) -> Optional[PromptTemplate]:
        return await self.storage.get_by_version(name, version)

    async def render(self, name: str, variables: dict, version: Optional[int] = None) -> str:
        """渲染模板，默认用最新版本"""
        if version:
            template_obj = await self.storage.get_by_version(name, version)
        else:
            template_obj = await self.storage.get_latest(name)

        if not template_obj:
            raise GatewayException(
                status_code=404,
                message=f"Prompt template '{name}' version {version or 'latest'} not found",
                code="prompt_not_found",
                type="invalid_request_error",
            )

        template = self.env.from_string(template_obj.template)
        try:
            return template.render(**variables)
        except jinja2.TemplateError as e:
            raise GatewayException(
                status_code=400,
                message=f"Failed to render prompt template: {e}",
                code="prompt_render_error",
                type="invalid_request_error",
            )

    async def list_versions(self, name: str) -> list[int]:
        return await self.storage.list_versions(name)

    async def list_templates(self) -> list[str]:
        return await self.storage.list_templates()

    async def delete_template(self, name: str) -> bool:
        return await self.storage.delete_template(name)
