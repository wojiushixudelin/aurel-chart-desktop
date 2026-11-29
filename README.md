# AUREL Chart Desktop

A lightweight native Windows chart and historical trade review client built
with Qt Widgets and QPainter. No browser, Electron or WebView is embedded.

## Features

- Candlesticks with zoom, pan, crosshair and paginated historical loading.
- Year, quarter, month, day, H4/H1 and M30/M15/M5/M1 chart frames.
- MA20, EMA50, Bollinger bands, RSI14 and volume.
- Paginated strategy catalogue and archived trade entry/exit/P&L markers.
- Click a backtest trade to inspect its chart, entry, stop and target.
- User-configured authenticated HTTPS endpoint, incremental refresh, a single
  network worker, connection reuse and bounded chart caches.
- Windows DPAPI protects credentials for the current Windows user.

This client cannot place orders, close positions or enable trading. It displays
archived backtest records separately from market candles. It does not bundle
a trading service, strategies, market databases or server credentials. Backtest
profits are historical research results, not predictions or guarantees.

## Install / build status

Current prerelease builds are **unsigned development builds**. Smart App Control
may prevent installation and execution. A public code-signing application is
being prepared; no signed build or successful enrollment is claimed.

Windows x64, Python 3.12 and Inno Setup 7 are used for development:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m desktop.app
.\tools\build.ps1
```

The build produces an EXE installer under `build/installer`. Configure your
HTTPS server and desktop read-only key through **服务器连接**. No endpoint or
deployment credentials are built into this repository. See [API.md](API.md)
for the expected read-only interface.

## License and dependencies

Project code: MIT. Qt for Python / Shiboken6: LGPLv3; dynamically linked,
replaceable libraries. Corresponding library sources are available from
https://download.qt.io/official_releases/QtForPython/ . License notices accompany
builds in `_internal/licenses`; replacing compatible LGPL libraries and reverse
engineering for debugging those modifications is permitted as required by LGPL.

## Code signing policy

See [CODE_SIGNING.md](CODE_SIGNING.md). The project is not yet enrolled in
SignPath Foundation. Signing will require an approved account and explicit
maintainer release approval; unsigned prereleases are clearly labelled.

Maintainer: [wojiushixudelin](https://github.com/wojiushixudelin).
Privacy and security: [SECURITY.md](SECURITY.md).
