from fastapi import HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel


class ErrorDetail(BaseModel):
    message: str
    type: str
    code: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


class GatewayException(HTTPException):
    """统一业务异常，自动转换为 OpenAI 兼容错误格式"""

    def __init__(self, status_code: int, message: str, code: str, type: str = "server_error"):
        super().__init__(status_code=status_code)
        self.message = message
        self.code = code
        self.type = type

    def to_response(self) -> JSONResponse:
        return JSONResponse(
            status_code=self.status_code,
            content=ErrorResponse(
                error=ErrorDetail(
                    message=self.message,
                    type=self.type,
                    code=self.code,
                )
            ).model_dump(),
        )