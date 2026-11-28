# Contributing

## Development

```bash
bash scripts/bootstrap.sh
source .venv/bin/activate
python -m unittest discover -s tests -t .
```

## Public package

- `src/wayfolio` is the package; `examples/workspace` is the public workspace
  template copied into wheels by Hatch.
- Keep personal place data, SinoGDB GPKG, Amap POI dumps and generated PDFs out
  of the public package.
- Run `python -m build --wheel` and test `wayfolio init` / `wayfolio demo` in a
  clean workspace before releases.

## License of contributions

By contributing you agree that code contributions are MIT-licensed. Do not add
third-party data/assets without a compatible license and a NOTICE entry.
