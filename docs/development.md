# Development

## Layout

```
burundi-geo.json        master data (edit this, rebuild the rest)
burundi.py              command-line tool and Python module
burundi.mjs             JavaScript module
dart/                   Dart package
tools/build_exports.py  rebuilds burundi-geo.geojson, burundi-geo.csv, former-areas.json
tools/build_images.py   rebuilds the SVG pictures in docs/images (maps and CLI examples)
tools/validate.py       checks every data file
tools/former-source.json  input for former-areas.json
tests/test_burundi.py   tests for the command line and module
docs/                   documentation
```

## Everyday commands

Run from the repository root.

```
python tools/validate.py              # check the data
python tools/build_exports.py         # rebuild the three generated files
python tools/build_images.py          # rebuild docs/images (rerun after data or CLI output changes)
python -m unittest discover tests     # run the tests
cd dart && dart analyze && dart test  # check the Dart package
```

## Changing the data

1. Edit `burundi-geo.json`.
2. `python tools/build_exports.py`
3. `python tools/validate.py`
4. `python -m unittest discover tests`
5. Add a line to `CHANGELOG.md`.

`validate.py` checks ids, parent prefixes, counts against `stats`, that each centre lies inside its boundary, that rings are closed, coordinates are inside Burundi, and that `water.json`, `roads.json` and `former-areas.json` are well formed.

## Changing the command-line tool

- Keep standard library only.
- Keep the grammar in [cli.md](cli.md): global options anywhere, kind flags narrow, exact before partial, no guessing, data on stdout and notes on stderr.
- Every new flag needs: help text, an example in the command's epilog, a section in `docs/cli.md`, and a test.
- JSON, CSV and GeoJSON output are stable. Do not rename fields without a version bump and a changelog line.
- After editing, reinstall with `pip install . --force-reinstall --no-deps` to try the installed `burundi-m`.

## Continuous checks

The workflow in `.github/workflows/validate.yml` runs on every push and pull request: validate the data, run the tests, confirm the generated files are up to date (`git diff --exit-code`), and smoke test the command line.

## Release checklist

1. Update the version in `burundi.py` (`__version__`), `pyproject.toml`, `CITATION.cff` and `dart/pubspec.yaml` if the Dart package changed.
2. Write the `CHANGELOG.md` entry with the date.
3. Run all the commands under Everyday commands.
4. Commit, push, and wait for the green check.
5. Tag and publish: `git tag v1.0.0 && git push origin v1.0.0`, then create a GitHub release from the tag.

## Publishing the packages

Publishing needs your own accounts, so it is done by hand.

**PyPI (`pip install burundi-m`)**

1. Make an account at pypi.org and create an API token. Check first that the name `burundi-m` is free (open `https://pypi.org/project/burundi-m/`).
2. Build and check: `python -m pip install build twine`, then `python -m build` and `python -m twine check dist/*`.
3. Try it on the test site first: `python -m twine upload --repository testpypi dist/*`.
4. Publish: `python -m twine upload dist/*`. A version can be uploaded only once, so bump the version for every release.

The installed command downloads `burundi-geo.json` on first use and keeps a copy in `~/.burundi-map`. Run `burundi-m --update provinces` to refresh it.

**pub.dev (Dart package `burundi_geo`)**

1. From `dart/`, run `dart pub publish --dry-run` and fix anything it reports.
2. Run `dart pub publish` and sign in with your Google account when asked.
3. The package reads the data from GitHub, so the repository must stay public.
