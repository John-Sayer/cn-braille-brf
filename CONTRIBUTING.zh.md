[English](CONTRIBUTING.md) | 简体中文

# 贡献指南

欢迎提交有助于提升国家通用盲文转换准确度、审校工具体验或文档清晰度的改进。

## 贡献约定

- 保持本仓库通用与设备无关，不硬编码特定书籍内容、具体硬件型号或本机绝对路径。
- 不要提交第三方引擎二进制文件、加密词库数据或生成的 `.brf` 产物。
- 提交 Pull Request 前请先运行单元测试：

```bash
python -m unittest discover -s tests -v
```

- 所有提交的贡献均按 [Apache License 2.0](LICENSE) 发布。
