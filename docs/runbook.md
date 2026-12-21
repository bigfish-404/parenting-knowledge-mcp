# 从本地 EPUB 到只读检索

本书的输入是仓库根目录中唯一的《美国儿科学会育儿百科（第七版）》EPUB。使用 Python 3.12 或更新版本，在项目根目录执行。原书、逐字短引、批次输出、审查记录和索引留在本机。Git 保存改写后的卡片、定位符和不含原文的核对记录。

## 1　离线导入

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python scripts/ingest.py
.venv/bin/python scripts/distill.py plan
```

清单中的 batch 是小节身份。模型执行时将相邻小节打包，每组最多 32 节，目标上限 13,500 字符，单个长节保持完整。编号只用于当前版任务，更新书籍时应在独立工作目录中重新导入，不能混入旧草稿。

## 2　模型处理

通过已登录的 Codex CLI 向 GPT-6.3 Astra 发送所选小节。每次使用独立的只读临时目录，模型输出和运行缓存保存在 local。没有设置其他模型降级。执行会使用当前账号额度。以下命令按顺序执行，只有上一步成功后才运行下一步。

```sh
.venv/bin/python scripts/distill.py extract
.venv/bin/python scripts/render.py
.venv/bin/python scripts/distill.py review
.venv/bin/python scripts/render.py
```

可以用 `--workers 1` 限制并发。抽取支持 `--only b000` 等批号，部分结果不能当作全书。相同模型和输入摘要命中本地缓存时复用已有结果。核对 local/runs 下的 gaps 和 local/rejected.json，分别处理没有主张的章节、定位失败和被驳回卡片。修改已提交卡片前先检查 Git 差异，转换器遇到手改会停止。

首轮渲染使用上游 IR 与育儿扩展验证候选。第二轮按独立上下文中的同模型复核结果生成 active 状态。复核检查命题是否忠于书中条件，医学内容的当下有效性仍需另行核实。图表未识别部分请用原书核对。
