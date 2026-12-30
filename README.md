# Nashc KernelSU-Next Builder

Automated GitHub Actions builder for **Realme 8 4G (`nashc` / `RMX3085`)** compiling the latest kernel tree from [`pradeepdhibar/android_kernel_realme_nashc`](https://github.com/pradeepdhibar/android_kernel_realme_nashc) (`lineage-23.2-nashc`) with the latest [`KernelSU-Next`](https://github.com/KernelSU-Next/KernelSU-Next) (`legacy` branch for Linux 4.19 non-GKI).

## Features

- **Auto-update check every 3 hours (`schedule`)**: Checks upstream `KernelSU-Next/KernelSU-Next` (`legacy`) and `pradeepdhibar/android_kernel_realme_nashc` (`lineage-23.2-nashc`).
- **Smart Release publishing**: Only triggers a full build when either KernelSU-Next or the kernel tree has a new commit (or when run manually via **Run workflow**), then publishes a flashable **AnyKernel3** ZIP to **GitHub Releases**.
- **Clean tree integration**: Applies KernelSU-Next 4.19 manual hooks cleanly at build time via [`scripts/apply_ksu_hooks.py`](scripts/apply_ksu_hooks.py) without modifying the upstream non-KSU kernel branch.
- **AOSP Clang (`clang-r547379`) + AnyKernel3**: Uses `LLVM=1 LLVM_IAS=1` with toolchain caching for faster rebuilds.

## Manual Build

Go to **Actions -> Build Nashc Kernel (KernelSU-Next) -> Run workflow**.
