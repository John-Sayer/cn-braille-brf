English | [简体中文](CONTRIBUTING.zh.md)

# Contributing

Contributions that improve Chinese National Common Braille conversion accuracy, word segmentation diagnostics, or documentation are welcome.

## Guidelines

- Keep this repository general-purpose and device-agnostic; do not hardcode specific books, hardware models, or local paths.
- Do not commit third-party engine binaries, encrypted dictionary files, or generated `.brf` artifacts.
- Run the test suite before submitting a pull request:

```bash
python -m unittest discover -s tests -v
```

- All contributions are licensed under the [Apache License 2.0](LICENSE).
