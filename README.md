# Nashc Kernel (KernelSU-Next + SUSFS)

Custom Linux 4.19 kernel for **Realme 8 4G (`nashc` / `RMX3085`)** with **KernelSU-Next (`UAPI v4`)**, **SUSFS v2.2.0**, and banking/root-hiding patches.

## Download

Grab the latest flashable AnyKernel3 ZIP from the [Releases](https://github.com/pradeepdhibar/KernelSU-Next-Builder/releases) page.

- **Required Manager APK**: [`KernelSU_Next_v3.4.0_33294-release.apk`](https://github.com/KernelSU-Next/KernelSU-Next/releases/download/v3.4.0/KernelSU_Next_v3.4.0_33294-release.apk)
  - Do **not** use `v3.4.1` / `v3.4.2` (`UAPI v5`), as this 4.19 kernel uses `UAPI v4`.

## Installation Guide

### First-Time Install (Switching from Magisk or Stock Kernel)

1. **If you currently use Magisk (Important):**
   - Open Magisk → **Uninstall Magisk → Restore Images** (or flash your ROM's clean `boot.img`).
   - AnyKernel3 preserves the existing boot ramdisk, so flashing over a Magisk-patched boot image will leave both Magisk and KernelSU active and cause conflicts/bootloops.
2. Boot into **OrangeFox / TWRP Recovery**.
3. Tap **Install**, select `Nashc-KSUN-SUSFS-*.zip`, and flash it.
4. Reboot to System.
5. Install [`KernelSU_Next_v3.4.0_33294-release.apk`](https://github.com/KernelSU-Next/KernelSU-Next/releases/download/v3.4.0/KernelSU_Next_v3.4.0_33294-release.apk).
6. *(Optional)* Flash [`susfs4ksu-module`](https://github.com/sidex15/susfs4ksu-module) in the KernelSU Next **Modules** tab and reboot to configure SUSFS hiding.

### Updating from an Existing KernelSU-Next Build

- Flash the newer `Nashc-KSUN-SUSFS-*.zip` in **OrangeFox / TWRP** (or via **Kernel Flasher**) and reboot. Your manager app, allowlist, and modules remain intact.
