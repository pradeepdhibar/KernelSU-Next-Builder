# Nashc KernelSU-Next + SUSFS Builder

Automated GitHub Actions builder for **Realme 8 4G (`nashc` / `RMX3085`)** compiling the kernel tree from [`pradeepdhibar/android_kernel_realme_nashc`](https://github.com/pradeepdhibar/android_kernel_realme_nashc) (`lineage-23.2-nashc`, reverted cleanly onto `c13d37551e` base by default) with [`sidex15/KernelSU-Next`](https://github.com/sidex15/KernelSU-Next) (`legacy-susfs-v2`) and **SUSFS v2.2.0** (`patches/nashc-4.19-susfs-v2.2.0.patch`).

## Features

- **Auto-update check every 3 hours (`schedule`)**: Checks upstream `sidex15/KernelSU-Next` (`legacy-susfs-v2`) and `pradeepdhibar/android_kernel_realme_nashc` (`lineage-23.2-nashc`).
- **Smart Release publishing**: Only triggers a full build when either KernelSU-Next or the kernel tree has a new commit (or when run manually via **Run workflow**), then publishes a flashable **AnyKernel3** ZIP to **GitHub Releases**.
- **SUSFS v2.2.0 + Banking Spoof + Manual Hooks**: Applies [`patches/nashc-4.19-susfs-v2.2.0.patch`](patches/nashc-4.19-susfs-v2.2.0.patch), [`patches/nashc-banking-spoof.patch`](patches/nashc-banking-spoof.patch) (SafetyNet `/proc/cmdline` flags, `/system/addon.d` hide, `lineage`/`jit-zygote-cache` maps spoof), and [`scripts/apply_ksu_hooks.py`](scripts/apply_ksu_hooks.py) cleanly at build time.
- **AOSP Clang (`clang-r547379`) + AnyKernel3**: Uses `LLVM=1 LLVM_IAS=1` with toolchain caching.

## Manual Build

Go to **Actions -> Build Nashc Kernel (KernelSU-Next) -> Run workflow**.
