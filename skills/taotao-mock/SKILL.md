---
name: taotao-mock
description: 在 tt:mock、契约测试环节或用户明确要求生成 Go 接口替身、httptest 假服务、RPC fake 或 OpenAPI mock 服务时使用。仅咨询时说明做法。常规补测试不触发。
metadata:
  version: 1.0.1
  short-description: Go mock 工具箱
---

# taotao-mock — Go mock 工具箱

仅咨询时给出可选方案和示例，不改文件、不启动服务。生成测试替身时优先用已有依赖。仅在用户要求可运行服务时配置启动方式，启动前确认授权范围和端口，默认仅监听回环地址。不要自动下载依赖。

## Step 1 — 判断场景

| 场景 | 推荐 | 原因 |
|---|---|---|
| 单测里替换自己定义的小接口（repo、client） | **手写 fake**（结构体 + 可配置返回值） | 可读、不依赖生成工具、重构时编译器帮你找出要改的地方 |
| 需要断言调用次数/参数顺序，或接口方法多 | **mockery**（项目已用）或 **go.uber.org/mock** 的 mockgen | 按 `docs/rules/tech-selection.md` 中登记的那个；都没登记就问用户选一个并登记 |
| 被测代码直接发 HTTP 请求给下游 | **httptest.NewServer** | 走真实 HTTP 栈，能测超时、状态码、畸形响应 |
| 下游/调用方需要一个可运行的假服务（联调、前端、压测前） | **Prism**：`prism mock api/openapi.yaml` | 从契约生成，字段与契约天然一致；`-d` 动态示例数据 |
| RPC（gRPC / Kitex）下游 | 对生成的 client 接口做 fake；gRPC 可用 `bufconn` 起进程内服务 | 不依赖网络，测试稳定 |
| SQL | 优先 testcontainers 起真库；纯逻辑分支用 sqlmock | mock SQL 字符串易与真实行为偏离 |
| Redis | miniredis | 进程内、行为接近真实 |

## Step 2 — 生成

**手写 fake**：

```go
type fakeNotifier struct {
	err   error
	calls []int64
}

func (f *fakeNotifier) NotifyCancelled(ctx context.Context, id int64) error {
	f.calls = append(f.calls, id)
	return f.err
}
```

**mockery**（`.mockery.yaml` 集中配置，生成到 `internal/mocks/` 或同包 `mock_*_test.go`）：

```bash
mockery --name=OrderStore --dir=internal/order/repo --output=internal/mocks --with-expecter
```

**gomock**：

```go
//go:generate mockgen -source=store.go -destination=mock_store_test.go -package=repo
```

**httptest**（覆盖四种场景）：

```go
srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
	switch r.URL.Query().Get("id") {
	case "404": w.WriteHeader(http.StatusNotFound)
	case "slow": time.Sleep(2 * time.Second) // 配合客户端 1s 超时
	case "empty": w.Write([]byte(`{"data":[]}`))
	default: w.Write([]byte(`{"data":[{"id":1}]}`))
	}
}))
t.Cleanup(srv.Close)
```

**Prism**：

```bash
prism mock api/openapi.yaml -h 127.0.0.1 -p 4010     # 仅使用已安装的 Prism
prism mock api/openapi.yaml -h 127.0.0.1 -p 4010 -d  # 动态数据
# 强制某个响应码：curl -H 'Prefer: code=500' http://127.0.0.1:4010/api/v1/order/cancel
```

仅按用户要求将启动命令写入 Makefile 或 README。

## Step 3 — 约束

- 有契约文件就从契约生成，不手写字段；没有契约时字段以 Design 的接口定义为准；
- 至少覆盖：正常、空数据、业务错误码、超时/5xx；
- mock 代码与生产代码隔离：放 `_test.go`、`internal/mocks/`（只被测试 import），或用 build tag；mock 服务不进入生产构建与部署；
- 生成后在授权范围内运行测试，或对已启动的本地 mock 服务做一次请求，附结果。临时服务验证完即关闭，无法执行时标明未验证。

## Step 4 — 输出

mock 文件位置、生成/启动命令、覆盖的场景清单、验证结果。
