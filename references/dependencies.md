# Optional dependencies and external tools

No third-party tool, package source, compiled library, font, firmware or key is
bundled. Obtain only what the current stage needs. Use an isolated environment
matching your Python version, architecture and platform; record actual versions
in the project's private report. The links below identify upstream acquisition
channels, not fixed versions required by every engine.

## Python

Obtain Python 3.11+ from [python.org](https://www.python.org/downloads/). The core
text, binary-contract and ZIP-manifest helpers use the standard library.

| Optional package | Used for | Obtain |
|---|---|---|
| Pillow | Raster masks, PNG inspection, atlas packing | [PyPI](https://pypi.org/project/Pillow/) |
| NumPy | Pixel buffers and indexed-font tests | [PyPI](https://pypi.org/project/numpy/) |
| fontTools | TTF/OTF cmap, outline and subset inspection | [PyPI](https://pypi.org/project/fonttools/) |
| freetype-py | Explicit FreeType outline/raster comparison | [PyPI](https://pypi.org/project/freetype-py/) |
| SciPy | Optional circular morphological filtering | [PyPI](https://pypi.org/project/scipy/) |
| UnityPy | Unity serialized-file/bundle inspection | [PyPI](https://pypi.org/project/UnityPy/), [upstream](https://github.com/K0lb3/UnityPy) |
| texture2ddecoder | Read-only BC/ASTC texture preview | [PyPI](https://pypi.org/project/texture2ddecoder/) |
| PyInstaller | Optional Windows patcher EXE build/readback | [PyPI](https://pypi.org/project/pyinstaller/) |
| pycdlib | Independent synthetic ISO fixtures/readback | [PyPI](https://pypi.org/project/pycdlib/) |
| PyYAML | Optional skill metadata validation | [PyPI](https://pypi.org/project/PyYAML/) |

For the optional font/texture and synthetic-test paths, install into your own
selected environment:

```text
python -m venv .venv
python -m pip install Pillow numpy fonttools freetype-py scipy UnityPy texture2ddecoder
```

Activate the environment first, or invoke its interpreter explicitly. Install
`PyInstaller pycdlib` separately when building/testing an ISO patcher. Tcl/Tk
must be available in that Python installation for the Windows UI; check an
isolated Tcl/Tk import before building. `PyYAML` is only needed for an optional
external skill validator. Keep installed packages outside the repository.

Install from PyPI or the upstream's documented release channel; review the actual
package license and wheel compatibility. This repository's MIT license does not
relicense external packages or fonts, including the runtime bundled by an EXE.

## Native inspection and resource tooling

| Need | Upstream acquisition | Boundary |
|---|---|---|
| Static native code analysis | [Ghidra](https://github.com/NationalSecurityAgency/ghidra/releases) | Separate installation; inspect code without launching it |
| Managed assembly inspection | [ILSpy](https://github.com/icsharpcode/ILSpy/releases), [dnSpyEx](https://github.com/dnSpyEx/dnSpy/releases) | Do not load a game's assembly for execution |
| Managed IL rewriting | [Mono.Cecil](https://github.com/jbevain/cecil) and its documented NuGet package | Compile a separate guarded project; prove saved IL/metadata |
| PSB/MPSB resources | [FreeMote](https://github.com/UlyssesWu/FreeMote/releases) | Use the matching PsbDecompile/PsBuild utilities and verify version/format |
| Archive investigation | [QuickBMS](https://aluigi.altervista.org/quickbms.htm), [7-Zip](https://www.7-zip.org/) | Obtain format scripts from their own authors and inspect their licenses/contracts |
| Switch override format | [Atmosphère](https://github.com/Atmosphere-NX/Atmosphere) | Follow the actual target loader/version; no firmware/keys are supplied |
| Vita override/toolchain | [rePatch](https://github.com/dots-tb/rePatch-reDux0), [VitaSDK toolchain](https://github.com/vitasdk/vita-toolchain) | Verify target version and native container; tools do not provide game files |
| Optional secret scanner | [Gitleaks](https://github.com/gitleaks/gitleaks/releases) | Download separately; inspect the staged tree and Git history before publication |

CPK repacking, executable encryption/signing and proprietary engine adapters are
not supplied as universal tools. Obtain an appropriately licensed implementation
from its upstream for the proved format, or implement a bounded adapter in a
separate private project. Do not transplant a historical tool cache, SDK, keyset
or firmware binary. No extraction/decryption credentials belong in logs, reports,
commits or release packages.

## Fonts

Acquire outlines and licenses directly from projects such as
[Source Han Sans](https://github.com/adobe-fonts/source-han-sans),
[Source Han Serif](https://github.com/adobe-fonts/source-han-serif) or
[LXGW WenKai](https://github.com/lxgw/LxgwWenKai). These are examples of acquisition
channels, not a default family selection. Match the actual original style and
required repertoire; honor the user's selected family/weight and preview gate.
Noncommercial-only licenses require an appropriate release scope. Record and
ship notices when required, but keep source font files out of this repository.
