# EPUB 插图识别与核对

执行 `python3 scripts/ingest.py` 后，在本地运行以下命令。首次运行需要能调用 GPT‑6.3 Astra 的 Codex CLI 登录，模型会收到书内图片。图片、原始转录、模型日志与复核记录都位于 Git 忽略的 `local/images/` 中。

```sh
python3 scripts/images.py --repair
python3 scripts/images.py --repair --offline
python3 -m unittest discover -s tests -p test_images.py -v
```

第一条按原书引用顺序提取图像，并在独立的只读任务中识别和复核。两路并发，每次最多 12 张图。程序按源文件名归并重复引用，保留所有节 ID 和重复出现次数。识别只使用原图，不以相邻段落推测图中细节。程序拒绝顺序号错乱、少图、无原因的疑点等输出。每批失败最多尝试三次，成功结果按模型、提示词和有序图片摘要缓存。

`--repair` 对有复核异议的图再做一轮识别和独立核对，每组最多 6 张。只采用通过复核的新记录。第二条命令用本地原书和已完成的缓存重建相同索引，不联网。缓存缺失或结果摘要不符会停止重建。图像文件由原书按 SHA-256 重新生成，原书摘要需匹配导入清单。

`local/images/index.json` 的 `source_sha256` 对应 EPUB 版本，`model` 记录请求模型。每个 `images[]` 包含稳定的图片 ID、原始文件名、图像 SHA-256、`sections`、`kind`、`description`、转录 `text`、`uncertain`、`notes` 和 `review`。图片字节保存在 `local/images/files/<sha256>.jpg`。本书的图片均为 JPEG。

`matched` 表示第二个模型任务认可描述与可见内容的一致性。密集曲线、模糊字形等仍可能标为 `uncertain`。对 `flagged` 的内容应回看原图。复核由同一模型独立调用完成，不能据此推断临床正确性。图表不作为儿童个体数值判断或操作步骤的直接依据。

本版共 264 处引用，263 张独立图片。第二轮仍有两处异议，按图像 SHA-256 定位回看原图。00240 只保留可见的四个叶片图案，00027 保留上图左下角的 40 刻度。这两条经裁定的记录也计入 matched，并保留 uncertain。共 20 张有不确定项。可查阅[逐图清单](../knowledge/reviews/images.json)，图像及转录仅在本地。
