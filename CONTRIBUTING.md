# Contributing

Thank you for helping. The most useful contributions are corrections to names, ids and boundaries, and population figures with a source.

## Reporting a problem

Open an issue and say:

- the place (name and id),
- what is wrong and what it should be,
- a source if you have one (official list, census table, map).

## Sending a change

1. Fork the repository and make a branch.
2. Read [docs/development.md](docs/development.md).
3. Change `burundi-geo.json` (not the generated files), then run:

   ```
   python tools/build_exports.py
   python tools/validate.py
   python -m unittest discover tests
   ```

4. Add a line to `CHANGELOG.md`.
5. Open a pull request that explains the change and its source.

## Code changes

Keep `burundi.py` standard library only, follow the grammar in [docs/cli.md](docs/cli.md), and add a test for every new flag or command.

## Licence

By contributing you agree that your contribution is licensed under the same terms as the project (see [LICENSE](LICENSE)).
