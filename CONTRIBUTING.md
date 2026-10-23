# Working on Nodus

[Back to Nodus](README.md)

The frontend uses Expo 57, React Native Web, and Expo Router. Python provides the API and SSH gateway. The iPhone release is a SwiftUI/WKWebView shell for the private interface.

## Local checks

Use Node 24 and a Python environment with the backend dependencies pinned in CI:

```sh
npm ci --ignore-scripts --no-audit --no-fund
node scripts/patch-query-string.cjs
npx --no-install tsc --noEmit
node --test --test-concurrency=1 tests/*.test.cjs
python3 -m unittest discover -s backend -p 'test*.py'
python3 -m unittest discover -s tests -p 'test_release_install.py'
npx --no-install expo export --platform web --output-dir dist
```

The hash-checked query-string compatibility patch is required when dependency install scripts are skipped. Normal npm installation runs it through postinstall.

Use the [release workflow](.github/workflows/release.yml) for complete build, scoped lint, Swift checks, and packaging commands. The [release review](RELEASE_V1.md) tracks remaining dependency advisories.

## Changes to device control

Never exercise shutdown, wake, or schedule writes as unattended tests against real machines. Use isolated fixtures, then verify intended behavior with the device owner. Keep pairing codes, tokens, SSH private keys, and notification credentials out of source and screenshots.

A new device address alone does not install a controller adapter, power bridge, or SSH target. Preserve host-key verification and normal-account terminal access.

## Documentation images

README images live in <code>docs/images/</code>. Use actual app captures with sample devices and label previews. The diagram describes the private phone-to-controller path and separate laptop endpoints. Do not imply unsupported fresh-server installation or arbitrary-device discovery.
