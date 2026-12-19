# PyTorch 训练、验证与断点恢复

下例适用于单设备、单标签多分类。假定加载器返回张量 `(x, y)`，标签为从零开始的类别索引，模型直接输出 `[B, C]` 的 logits。使用不加权、无忽略标签的交叉熵。模型先移到目标设备，再据其参数构造优化器。

```python
import torch
from torch.nn import functional as F


def run_epoch(model, loader, device, optimizer=None):
    training = optimizer is not None
    model.train(training)
    loss_sum = 0.0
    count = 0
    with torch.set_grad_enabled(training):
        for x, y in loader:
            x, y = x.to(device), y.to(device)
            if y.ndim != 1 or y.dtype != torch.long or not y.numel():
                raise ValueError("期望非空的一维整数类别索引")
            if training:
                optimizer.zero_grad(set_to_none=True)
            logits = model(x)
            if logits.ndim != 2 or logits.shape[0] != y.shape[0]:
                raise ValueError("期望每个样本一行 logits")
            loss = F.cross_entropy(logits, y)
            if not torch.isfinite(loss):
                raise FloatingPointError("损失出现 NaN 或 Inf")
            if training:
                loss.backward()
                optimizer.step()
            loss_sum += loss.detach().item() * y.numel()
            count += y.numel()
    if count == 0:
        raise ValueError("加载器没有返回样本")
    return loss_sum / count
```

训练时传入优化器，验证时省略。验证同时切换到评估模式并关闭梯度。按样本数汇总损失，避免末批过小导致均值偏差。使用类别权重、忽略标签或变长序列时按损失实际分母汇总。分布式验证先汇总各进程分子和分母，排除采样器为凑齐批次重复的样本。

## 定位训练异常

- 关闭随机增强，以固定小批次检查 logits、标签范围、损失、梯度范数和参数更新。多标签任务检查每个类别的独立目标和对应损失。若损失不降，核对参数是否被冻结、优化器是否持有正确参数及学习率是否有效。
- 验证前后对比参数和 BatchNorm 缓冲区，确认没有更新。再进入训练时切回训练模式。验证时固定数据顺序和变换，保留末批。
- 使用混合精度和梯度累积时，在更新边界完成梯度反缩放与裁剪。核对末尾不足一组的累积步数，记录实际优化器更新次数和学习率调整时机。

## 验证断点恢复

1. 分开保存用于推理的最佳权重与用于继续训练的最新检查点。优先在完整 epoch 的更新结束后保存，用临时文件写完再替换，保留上一份可恢复版本。
2. 恢复训练需保存模型、优化器、学习率调度器及适用的混合精度缩放器状态，下一轮编号、全局步数、最佳指标与早停计数，以及配置、切分和数据版本。保存所用随机数生成器、采样器和加载器的状态。多进程训练按进程记录随机状态。中途恢复还要处理批次位置、预取和未提交的累积梯度。
3. 只从可信来源加载。按相同参数组重建模型、优化器与调度器，加载各自状态，核对恢复后的实际学习率。还原随机状态后再建立下一轮迭代器。若数据顺序无法复现，明确记录恢复粒度。
4. 在相同环境对照连续训练两轮和一轮后重启再训练一轮，比较第二轮首批样本 ID、学习率、全局步数、损失与最终预测。按设备与精度确定容差，先查首个分歧点。
