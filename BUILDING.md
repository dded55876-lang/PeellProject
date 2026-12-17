# Windows build

GitHub Actions builds a standalone x64 executable on every push to `main`.
The output is `dist/Dota2Helper.exe`, published as the `Dota2Helper-Windows-x64` workflow artifact. Push a version tag such as `v1.0.0` to attach the executable to a GitHub Release.

The packaged app stores its cache and generated GSI configuration beside the executable, not in PyInstaller's temporary extraction directory.
