from typing import Optional

from fastapi import APIRouter, Depends, Request, Query

from schemas.prompt import (
    PromptTemplate,
    PromptTemplateCreate,
    PromptTemplateUpdate,
    PromptRenderRequest,
)
from services.prompt_service import PromptService

router = APIRouter()


def get_prompt_service(request: Request) -> PromptService:
    return request.app.state.prompt_service


@router.post("/prompts", response_model=PromptTemplate, status_code=201)
async def create_prompt(
    create: PromptTemplateCreate,
    service: PromptService = Depends(get_prompt_service),
):
    return await service.create_template(create)


@router.put("/prompts/{name}", response_model=PromptTemplate)
async def update_prompt(
    name: str,
    update: PromptTemplateUpdate,
    service: PromptService = Depends(get_prompt_service),
):
    return await service.update_template(name, update)


@router.get("/prompts/{name}", response_model=PromptTemplate)
async def get_prompt(
    name: str,
    version: Optional[int] = Query(None, description="指定版本，不传则取最新"),
    service: PromptService = Depends(get_prompt_service),
):
    if version:
        template = await service.get_by_version(name, version)
    else:
        template = await service.get_latest(name)

    if not template:
        from schemas.error import GatewayException
        raise GatewayException(
            status_code=404,
            message=f"Prompt template '{name}' version {version or 'latest'} not found",
            code="prompt_not_found",
            type="invalid_request_error",
        )
    return template


@router.get("/prompts/{name}/versions", response_model=list[int])
async def list_versions(
    name: str,
    service: PromptService = Depends(get_prompt_service),
):
    return await service.list_versions(name)


@router.get("/prompts", response_model=list[str])
async def list_prompts(
    service: PromptService = Depends(get_prompt_service),
):
    return await service.list_templates()


@router.post("/prompts/{name}/render")
async def render_prompt(
    name: str,
    body: PromptRenderRequest,
    version: Optional[int] = Query(None, description="指定版本，不传则取最新"),
    service: PromptService = Depends(get_prompt_service),
):
    rendered = await service.render(name, body.variables, version=version)
    return {"rendered": rendered}


@router.delete("/prompts/{name}", status_code=204)
async def delete_prompt(
    name: str,
    service: PromptService = Depends(get_prompt_service),
):
    deleted = await service.delete_template(name)
    if not deleted:
        from schemas.error import GatewayException
        raise GatewayException(
            status_code=404,
            message=f"Prompt template '{name}' not found",
            code="prompt_not_found",
            type="invalid_request_error",
        )