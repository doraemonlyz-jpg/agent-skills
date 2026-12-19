# 分类接口及隔离测试

以下三个代码块可顺序放进同一个测试模块。第一段只依赖 Python 3.11+ 标准库。后两段适用于已有 FastAPI、Pydantic 2、pytest 与兼容 TestClient 依赖的项目。示例约定标签只有 `pass` 和 `review`，未知值不可自动放行。

## 服务边界

```python
import asyncio
from collections.abc import Awaitable, Callable
from enum import StrEnum

Infer = Callable[[str], Awaitable[str]]


class Label(StrEnum):
    PASS = "pass"
    REVIEW = "review"


class InvalidLabel(Exception):
    pass


async def classify(text: str, infer: Infer, deadline: float) -> Label:
    async with asyncio.timeout_at(deadline):
        if asyncio.get_running_loop().time() >= deadline:
            raise TimeoutError
        raw = await infer(text)
        # A blocking adapter can finish late before the event loop cancels it.
        if asyncio.get_running_loop().time() >= deadline:
            raise TimeoutError
    try:
        return Label(raw)
    except ValueError as exc:
        raise InvalidLabel from exc
```

推理前后各核对一次截止时间。前者阻止过期请求调用模型，后者丢弃事件循环尚未来得及取消的迟到结果。适配器本身也要限制底层等待。这里假设适配器已将上游超时统一为 `TimeoutError`，其他异常需按项目约定单独映射。

## 路由

```python
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, StringConstraints


class Item(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=800)]


class Result(BaseModel):
    label: Label


def get_infer() -> Infer:
    raise RuntimeError("Offline example requires an injected adapter")


def make_app() -> FastAPI:
    app = FastAPI()

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": "invalid_request"})

    @app.post("/classify")
    async def route(item: Item, infer: Annotated[Infer, Depends(get_infer)]) -> Result:
        deadline = asyncio.get_running_loop().time() + 2.0
        try:
            return Result(label=await classify(item.text, infer, deadline))
        except TimeoutError as exc:
            raise HTTPException(504, detail="inference_timeout") from exc
        except InvalidLabel as exc:
            raise HTTPException(502, detail="invalid_label") from exc

    return app
```

这里使用独立的示例应用。集成到已有服务时，遵循其错误契约，避免影响无关路由。校验失败仅回传错误码，日志也应避免保留请求原文。此处两秒仅覆盖推理阶段。已有网关时限时取两者较早的截止时间。示例的默认依赖会立即报错，防止测试遗漏覆盖时误用真实模型。

## pytest 离线用例

```python
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient


@pytest.mark.parametrize(
    "text, reply, status, body, calls",
    [
        (" sample ", "review", 200, {"label": "review"}, 1),
        ("   ", "pass", 422, {"detail": "invalid_request"}, 0),
        ("x" * 801, "pass", 422, {"detail": "invalid_request"}, 0),
        ("sample", "other", 502, {"detail": "invalid_label"}, 1),
        ("sample", TimeoutError(), 504, {"detail": "inference_timeout"}, 1),
    ],
)
def test_classify(monkeypatch, text, reply, status, body, calls):
    app = make_app()
    fake = AsyncMock(side_effect=[reply])
    monkeypatch.setitem(app.dependency_overrides, get_infer, lambda: fake)
    with TestClient(app) as client:
        response = client.post("/classify", json={"text": text})
    assert response.status_code == status
    assert response.json() == body
    if calls:
        fake.assert_awaited_once_with("sample")
    else:
        fake.assert_not_called()
```

覆盖的键必须是路由注册时使用的同一个依赖函数。让同步提供函数返回异步替身，避免 FastAPI 将替身的可变参数当作请求字段。每个用例创建新应用和替身，pytest 负责还原该键。

注入 `TimeoutError` 只测错误映射。要测真实取消，让替身在 `asyncio.Event` 上挂起并在 `finally` 设置清理标记。等它进入后取消调用任务，断言调用方收到 `CancelledError` 且标记已设置。另测截止时间已过时替身未被调用。避免用长时间休眠猜测任务是否启动。
