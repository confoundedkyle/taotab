# Third-party notices

taoTAB Lite is a standalone local HTML application. The distributed HTML and
local recovery helper have no third-party runtime library dependency. Browser
built-in APIs and Python's standard library are provided by the user's browser
and Python installation, not distributed as part of the application.

The repository declares these development-only testing dependencies in
`lite/package.json`; they are not bundled in the Lite HTML:

| Tool | Version | Upstream license |
|---|---|---|
| Playwright | 1.62.1 | Apache License 2.0 ([upstream notice](https://github.com/microsoft/playwright/blob/main/LICENSE)) |
| axe-core | 4.10.3 | Mozilla Public License 2.0 ([upstream notice](https://github.com/dequelabs/axe-core/blob/develop/LICENSE)) |

Their original licenses and notices apply to those components and any
redistribution of them. Retain upstream notices when distributing third-party
code. ATS API credentials, scopes, integration permissions, program terms and
commercial agreements are governed by each provider, not by the MIT license.
