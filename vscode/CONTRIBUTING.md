# Contributing

## Development

```bash
cd vscode
npm install
npm test                                        # compile and run the unit tests
LAMDA_TEST_DIRS=/path/to/prodimo/data npm test  # also scan the LAMDA files there (recursively)
```

Or, without a system Node.js, from the repository root with pixi (environment `vscode`,
Node.js 22 from conda-forge, the same commands as the publish workflows):

```bash
pixi run vscode-test       # npm ci, then npm test
pixi run vscode-package    # npm ci, then npx @vscode/vsce package -> vscode/lamda-<version>.vsix
```

Open the `vscode` folder in VS Code and press `F5` to start an Extension Development Host.
Build a package with `npx @vscode/vsce package` and install it with
`code --install-extension lamda-<version>.vsix`.

## Releases

Set the version in `package.json`, add it to `CHANGELOG.md`, commit and push. Then publish a
GitHub release with the tag `extension-v<version>` (not as the latest release, which is the
Python package). The workflows `publish-vscode-marketplace.yml` and
`publish-vscode-openvsx.yml` publish it after approval.

## Code layout

- `src/scanner.ts`: tolerant scanner (no `vscode` import, unit-tested);
- `src/outline.ts`: outline tree and folding ranges (no `vscode` import, unit-tested);
- `src/locate.ts`: what is at a position (no `vscode` import, unit-tested);
- `src/info.ts`: hover texts and inlay hints (no `vscode` import, unit-tested);
- `src/diagnostics.ts`: runs `pylamda check --format json --stdin-filename`;
- `src/pylamda.ts`: how pylamda is run (settings);
- `src/extension.ts`: registers the providers;
- `syntaxes/lamda.tmLanguage.json`: TextMate grammar.
