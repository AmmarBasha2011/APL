<p align="center"><img src="assets/icons/apl/256.png" alt="APL logo" width="112"></p>

Last updated: 2026-12-30

# APL

APL is an Arabic programming language built on Python. Programs are written in
Arabic, compiled to plain Python, and run on CPython. The language has no
third-party dependencies; it uses only the Python standard library.

[Documentation](https://github.com/AmmarBasha2011/APL-Docs) ·
[Website](https://ammarbasha2011.github.io/APL/) ·
[Library catalog](https://ammarbasha2011.github.io/APL-Docs/libraries.html) ·
[Releases](https://github.com/AmmarBasha2011/APL/releases)

![Libraries](https://img.shields.io/endpoint?url=https://ammarbasha2011.github.io/APL-Docs/badge-libs.json)
![Last nightly test](https://img.shields.io/endpoint?url=https://ammarbasha2011.github.io/APL-Docs/badge-tested.json)
![Broken libraries](https://img.shields.io/endpoint?url=https://ammarbasha2011.github.io/APL-Docs/badge-broken.json)

## Status

APL is in alpha. The current release is **`v1.0.0-alpha.30`**.

Alpha means two things. The language and its tools can still change between
releases, so code written against one alpha may need small changes in the next.
And the installers are not code-signed. CI builds and tests on Linux, Windows and
macOS, but hands-on testing on Windows and macOS is still limited.

## Install

Installers are published on the
[releases page](https://github.com/AmmarBasha2011/APL/releases). Each one bundles
Python 3.11, so Python does not need to be installed separately.

| Platform | File | Size |
| --- | --- | --- |
| Windows | `APL-Setup-1.0.0-alpha.30.exe` | 46.8 MB |
| macOS, Apple Silicon | `APL-1.0.0-alpha.30-macos-arm64.pkg` | 42.9 MB |
| macOS, Intel | `APL-1.0.0-alpha.30-macos-intel.pkg` | 43.5 MB |
| Linux, Debian/Ubuntu amd64 | `APL-1.0.0-alpha.30-linux-amd64.deb` | 57.8 MB |

```sh
# Linux
sudo dpkg -i APL-1.0.0-alpha.30-linux-amd64.deb

# macOS (choose the package that matches the machine)
sudo installer -pkg APL-1.0.0-alpha.30-macos-arm64.pkg -target /
```

On Windows, run the `.exe`. It installs into `Program Files`, adds the install
folder to `PATH`, and creates a single Start Menu entry.

The installers are not signed. Windows SmartScreen shows "Unknown publisher":
choose **More info**, then **Run anyway**. On macOS, right-click the package and
choose **Open**.

Each release ships `SHA256SUMS.txt` with one SHA-256 hash per file. After
installing, check a download against it with APL itself:

```sh
عمار تحقق-تنزيل APL-1.0.0-alpha.30-linux-amd64.deb
```

It prints `سليم` and exits 0 when the file matches, and exits 1 with both hashes
when it does not.

There is no package-manager install yet. winget, Homebrew and AUR manifests are
generated in `packaging/` but not published; see
[`packaging/README.md`](packaging/README.md). The releases page is the supported
route.

### From source

Requires Python 3.11, the version CI tests.

```sh
git clone https://github.com/AmmarBasha2011/APL.git
cd APL
python apl.py نسخة
```

`عمار نسخة` prints the language version (`APL v1.13`), followed by the release it
was built from when it is a published build.

### Docker

```sh
docker build -t apl .
docker run --rm -v "$PWD":/work apl شغل hello.apl
```

## A short example

```apl
دالة تحية(اسم):
    ارجع "أهلاً يا " + اسم

لكل اسم في ["عمار", "سارة"]:
    اطبع تحية(اسم)
```

```text
$ عمار شغل hello.apl
أهلاً يا عمار
أهلاً يا سارة
```

## What it does

- **Arabic source, Python runtime.** Keywords, identifiers, error messages and
  the suggestions for misspelled names are Arabic. A syntax error names the
  file, line and column and marks the position with a caret under the offending
  token.
- **Readable translation.** `عمار ترجمة hello.apl` prints the Python the program
  compiles to.
- **Arabic-aware output.** Arabic and Latin text on the same line keep their
  direction, with the bidi marks that terminals need.
- **Libraries.** The catalog lists <!--عدد_المكتبات-->8556<!--/عدد_المكتبات--> Python libraries with Arabic descriptions; `عمار ثبت <name>` installs one.
- **Examples that are run, not just listed.** CI runs the full example suite from
  [APL-Examples](https://github.com/AmmarBasha2011/APL-Examples) on every push to
  `main`: 3,000 examples, all passing on the commit `v1.0.0-alpha.30` was built
  from.
- **One desktop entry.** The launcher opens 15 tools in one window: editor,
  playground, debugger, packager, lessons, games, examples, docs, projects,
  tests, formatter, profiler, store, repair and updates. Each also runs as a
  command.
- **Single files or standalone executables.** `عمار شغل program.apl` runs a
  program; `عمار بناء program.apl` builds a standalone executable.

## Documentation

- Full documentation: [APL-Docs](https://github.com/AmmarBasha2011/APL-Docs)
- Lessons: [`docs/tutorials`](docs/tutorials) — run them with `عمار درس شغّل`
- Library catalog: <https://ammarbasha2011.github.io/APL-Docs/libraries.html>
- Playground: <https://ammarbasha2011.github.io/APL/playground/>
- Programs, commands and language reference (Arabic): [programs](docs/programs.md) · [commands](docs/commands.md) · [language](docs/language.md)
- Contributing: [CONTRIBUTING.md](CONTRIBUTING.md)
- Code of conduct: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- Security policy: [SECURITY.md](SECURITY.md)

## License

APL is distributed under the Python Software Foundation License 2.0 (PSF-2.0).
It runs the Python interpreter and ships a modified copy of Python's translation
and runtime layer, so it carries the same license as Python. See
[LICENSE](LICENSE) and [NOTICE](NOTICE).
