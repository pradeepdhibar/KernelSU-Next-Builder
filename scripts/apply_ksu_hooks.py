#!/usr/bin/env python3
"""Idempotently integrate KernelSU-Next (legacy) manual hooks into Realme 8 (nashc) 4.19."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def replace_once(path: Path, anchor: str, replacement: str, marker: str) -> None:
    text = path.read_text(encoding="utf-8")
    if marker in text:
        print(f"[skip] {path.name}: already contains {marker}")
        return
    count = text.count(anchor)
    if count != 1:
        raise RuntimeError(
            f"{path}: expected 1 occurrence of anchor for {marker}, found {count}"
        )
    path.write_text(text.replace(anchor, replacement, 1), encoding="utf-8")
    print(f"[ok]   {path.name}: applied {marker}")


def ensure_lines(path: Path, lines: list[str]) -> None:
    text = path.read_text(encoding="utf-8")
    missing = [line for line in lines if line not in text]
    if not missing:
        print(f"[skip] {path.name}: defconfig options already set")
        return
    if not text.endswith("\n"):
        text += "\n"
    text += "\n" + "\n".join(missing) + "\n"
    path.write_text(text, encoding="utf-8")
    print(f"[ok]   {path.name}: appended {len(missing)} line(s)")


def setup_driver_link(kernel_dir: Path, ksu_dir: Path) -> None:
    drivers_dir = kernel_dir / "drivers"
    ksu_link = drivers_dir / "kernelsu"
    for stale in (kernel_dir / "KernelSU", kernel_dir / ".gitmodules"):
        if stale.is_symlink() or stale.is_file():
            stale.unlink()

    if ksu_link.is_symlink() or ksu_link.exists():
        if ksu_link.is_dir() and not ksu_link.is_symlink():
            import shutil

            shutil.rmtree(ksu_link)
        else:
            ksu_link.unlink()

    rel_target = os.path.relpath(ksu_dir / "kernel", drivers_dir)
    ksu_link.symlink_to(rel_target)
    print(f"[ok]   drivers/kernelsu -> {rel_target}")

    makefile = drivers_dir / "Makefile"
    mk_text = makefile.read_text(encoding="utf-8")
    if "kernelsu/" not in mk_text:
        if not mk_text.endswith("\n"):
            mk_text += "\n"
        mk_text += "obj-$(CONFIG_KSU) += kernelsu/\n"
        makefile.write_text(mk_text, encoding="utf-8")
        print("[ok]   drivers/Makefile: added kernelsu/")

    kconfig = drivers_dir / "Kconfig"
    kc_text = kconfig.read_text(encoding="utf-8")
    if 'drivers/kernelsu/Kconfig' not in kc_text:
        end_idx = kc_text.rfind("endmenu")
        if end_idx == -1:
            raise RuntimeError("drivers/Kconfig: endmenu not found")
        kc_text = (
            kc_text[:end_idx]
            + 'source "drivers/kernelsu/Kconfig"\n'
            + kc_text[end_idx:]
        )
        kconfig.write_text(kc_text, encoding="utf-8")
        print("[ok]   drivers/Kconfig: added kernelsu/Kconfig")


def apply_manual_hooks(kernel_dir: Path) -> None:
    # 1. drivers/input/input.c
    replace_once(
        kernel_dir / "drivers/input/input.c",
        "void input_event(struct input_dev *dev,\n"
        "\t\t unsigned int type, unsigned int code, int value)\n"
        "{\n"
        "\tunsigned long flags;\n",
        "#ifdef CONFIG_KSU\n"
        "extern bool ksu_input_hook __read_mostly;\n"
        "extern int ksu_handle_input_handle_event(unsigned int *type,\n"
        "\t\t\t\t\t unsigned int *code,\n"
        "\t\t\t\t\t int *value);\n"
        "#endif\n\n"
        "void input_event(struct input_dev *dev,\n"
        "\t\t unsigned int type, unsigned int code, int value)\n"
        "{\n"
        "\tunsigned long flags;\n\n"
        "#ifdef CONFIG_KSU\n"
        "\tif (unlikely(ksu_input_hook))\n"
        "\t\tksu_handle_input_handle_event(&type, &code, &value);\n"
        "#endif\n",
        "ksu_handle_input_handle_event",
    )

    # 2. fs/exec.c
    replace_once(
        kernel_dir / "fs/exec.c",
        "static int do_execveat_common(int fd, struct filename *filename,\n"
        "\t\t\t      struct user_arg_ptr argv,\n"
        "\t\t\t      struct user_arg_ptr envp,\n"
        "\t\t\t      int flags)\n"
        "{\n"
        "\treturn __do_execve_file(fd, filename, argv, envp, flags, NULL);\n",
        "#ifdef CONFIG_KSU\n"
        "extern int ksu_handle_execveat_ksud(int *fd,\n"
        "\t\t\t\t    struct filename **filename_ptr,\n"
        "\t\t\t\t    struct user_arg_ptr *argv,\n"
        "\t\t\t\t    struct user_arg_ptr *envp,\n"
        "\t\t\t\t    int *flags);\n"
        "extern int ksu_handle_execveat_sucompat(int *fd,\n"
        "\t\t\t\t\tstruct filename **filename_ptr,\n"
        "\t\t\t\t\tvoid *argv, void *envp,\n"
        "\t\t\t\t\tint *flags);\n"
        "#endif\n\n"
        "static int do_execveat_common(int fd, struct filename *filename,\n"
        "\t\t\t      struct user_arg_ptr argv,\n"
        "\t\t\t      struct user_arg_ptr envp,\n"
        "\t\t\t      int flags)\n"
        "{\n"
        "#ifdef CONFIG_KSU\n"
        "\tksu_handle_execveat_ksud(&fd, &filename, &argv, &envp, &flags);\n"
        "\tksu_handle_execveat_sucompat(&fd, &filename, &argv, &envp, &flags);\n"
        "#endif\n"
        "\treturn __do_execve_file(fd, filename, argv, envp, flags, NULL);\n",
        "ksu_handle_execveat_ksud",
    )

    # 3. fs/open.c
    replace_once(
        kernel_dir / "fs/open.c",
        "SYSCALL_DEFINE3(faccessat, int, dfd, const char __user *, filename, int, mode)\n"
        "{\n"
        "\treturn do_faccessat(dfd, filename, mode);\n",
        "#ifdef CONFIG_KSU\n"
        "extern int ksu_handle_faccessat(int *dfd,\n"
        "\t\t\t\tconst char __user **filename_user,\n"
        "\t\t\t\tint *mode, int *flags);\n"
        "#endif\n\n"
        "SYSCALL_DEFINE3(faccessat, int, dfd, const char __user *, filename, int, mode)\n"
        "{\n"
        "#ifdef CONFIG_KSU\n"
        "\tksu_handle_faccessat(&dfd, &filename, &mode, NULL);\n"
        "#endif\n"
        "\treturn do_faccessat(dfd, filename, mode);\n",
        "ksu_handle_faccessat",
    )

    # 4. fs/read_write.c
    replace_once(
        kernel_dir / "fs/read_write.c",
        "SYSCALL_DEFINE3(read, unsigned int, fd, char __user *, buf, size_t, count)\n"
        "{\n"
        "\treturn ksys_read(fd, buf, count);\n",
        "#ifdef CONFIG_KSU\n"
        "extern bool ksu_vfs_read_hook __read_mostly;\n"
        "extern void ksu_handle_sys_read(unsigned int fd);\n"
        "#endif\n\n"
        "SYSCALL_DEFINE3(read, unsigned int, fd, char __user *, buf, size_t, count)\n"
        "{\n"
        "#ifdef CONFIG_KSU\n"
        "\tif (unlikely(ksu_vfs_read_hook))\n"
        "\t\tksu_handle_sys_read(fd);\n"
        "#endif\n"
        "\treturn ksys_read(fd, buf, count);\n",
        "ksu_handle_sys_read",
    )

    # 5. fs/stat.c
    stat_path = kernel_dir / "fs/stat.c"
    replace_once(
        stat_path,
        "#if !defined(__ARCH_WANT_STAT64) || defined(__ARCH_WANT_SYS_NEWFSTATAT)\n"
        "SYSCALL_DEFINE4(newfstatat, int, dfd, const char __user *, filename,\n"
        "\t\tstruct stat __user *, statbuf, int, flag)\n"
        "{\n"
        "\tstruct kstat stat;\n"
        "\tint error;\n\n"
        "\terror = vfs_fstatat(dfd, filename, &stat, flag);\n",
        "#ifdef CONFIG_KSU\n"
        "extern int ksu_handle_stat(int *dfd,\n"
        "\t\t\t   const char __user **filename_user,\n"
        "\t\t\t   int *flags);\n"
        "extern void ksu_handle_newfstat_ret(unsigned int *fd,\n"
        "\t\t\t\t    struct stat __user **statbuf);\n"
        "extern void ksu_handle_fstat64_ret(unsigned long *fd,\n"
        "\t\t\t\t   struct stat64 __user **statbuf);\n"
        "#endif\n\n"
        "#if !defined(__ARCH_WANT_STAT64) || defined(__ARCH_WANT_SYS_NEWFSTATAT)\n"
        "SYSCALL_DEFINE4(newfstatat, int, dfd, const char __user *, filename,\n"
        "\t\tstruct stat __user *, statbuf, int, flag)\n"
        "{\n"
        "\tstruct kstat stat;\n"
        "\tint error;\n\n"
        "#ifdef CONFIG_KSU\n"
        "\tksu_handle_stat(&dfd, &filename, &flag);\n"
        "#endif\n\n"
        "\terror = vfs_fstatat(dfd, filename, &stat, flag);\n",
        "ksu_handle_stat(&dfd, &filename, &flag);",
    )
    replace_once(
        stat_path,
        "SYSCALL_DEFINE2(newfstat, unsigned int, fd, struct stat __user *, statbuf)\n"
        "{\n"
        "\tstruct kstat stat;\n"
        "\tint error = vfs_fstat(fd, &stat);\n\n"
        "\tif (!error)\n"
        "\t\terror = cp_new_stat(&stat, statbuf);\n\n"
        "\treturn error;\n",
        "SYSCALL_DEFINE2(newfstat, unsigned int, fd, struct stat __user *, statbuf)\n"
        "{\n"
        "\tstruct kstat stat;\n"
        "\tint error = vfs_fstat(fd, &stat);\n\n"
        "\tif (!error)\n"
        "\t\terror = cp_new_stat(&stat, statbuf);\n\n"
        "#ifdef CONFIG_KSU\n"
        "\tif (!error)\n"
        "\t\tksu_handle_newfstat_ret(&fd, &statbuf);\n"
        "#endif\n\n"
        "\treturn error;\n",
        "ksu_handle_newfstat_ret(&fd, &statbuf);",
    )
    replace_once(
        stat_path,
        "SYSCALL_DEFINE2(fstat64, unsigned long, fd, struct stat64 __user *, statbuf)\n"
        "{\n"
        "\tstruct kstat stat;\n"
        "\tint error = vfs_fstat(fd, &stat);\n\n"
        "\tif (!error)\n"
        "\t\terror = cp_new_stat64(&stat, statbuf);\n\n"
        "\treturn error;\n",
        "SYSCALL_DEFINE2(fstat64, unsigned long, fd, struct stat64 __user *, statbuf)\n"
        "{\n"
        "\tstruct kstat stat;\n"
        "\tint error = vfs_fstat(fd, &stat);\n\n"
        "\tif (!error)\n"
        "\t\terror = cp_new_stat64(&stat, statbuf);\n\n"
        "#ifdef CONFIG_KSU\n"
        "\tif (!error)\n"
        "\t\tksu_handle_fstat64_ret(&fd, &statbuf);\n"
        "#endif\n\n"
        "\treturn error;\n",
        "ksu_handle_fstat64_ret(&fd, &statbuf);",
    )
    replace_once(
        stat_path,
        "SYSCALL_DEFINE4(fstatat64, int, dfd, const char __user *, filename,\n"
        "\t\tstruct stat64 __user *, statbuf, int, flag)\n"
        "{\n"
        "\tstruct kstat stat;\n"
        "\tint error;\n\n"
        "\terror = vfs_fstatat(dfd, filename, &stat, flag);\n",
        "SYSCALL_DEFINE4(fstatat64, int, dfd, const char __user *, filename,\n"
        "\t\tstruct stat64 __user *, statbuf, int, flag)\n"
        "{\n"
        "\tstruct kstat stat;\n"
        "\tint error;\n\n"
        "#ifdef CONFIG_KSU\n"
        "\tksu_handle_stat(&dfd, &filename, &flag);\n"
        "#endif\n\n"
        "\terror = vfs_fstatat(dfd, filename, &stat, flag);\n",
        "SYSCALL_DEFINE4(fstatat64, int, dfd, const char __user *, filename,\n"
        "\t\tstruct stat64 __user *, statbuf, int, flag)\n"
        "{\n"
        "\tstruct kstat stat;\n"
        "\tint error;\n\n"
        "#ifdef CONFIG_KSU\n"
        "\tksu_handle_stat(&dfd, &filename, &flag);",
    )

    # 6. kernel/reboot.c
    replace_once(
        kernel_dir / "kernel/reboot.c",
        "SYSCALL_DEFINE4(reboot, int, magic1, int, magic2, unsigned int, cmd,\n"
        "\t\tvoid __user *, arg)\n"
        "{\n"
        "\tstruct pid_namespace *pid_ns = task_active_pid_ns(current);\n"
        "\tchar buffer[256];\n"
        "\tint ret = 0;\n",
        "#ifdef CONFIG_KSU\n"
        "extern int ksu_handle_sys_reboot(int magic1, int magic2,\n"
        "\t\t\t\t unsigned int cmd, void __user **arg);\n"
        "#endif\n\n"
        "SYSCALL_DEFINE4(reboot, int, magic1, int, magic2, unsigned int, cmd,\n"
        "\t\tvoid __user *, arg)\n"
        "{\n"
        "\tstruct pid_namespace *pid_ns = task_active_pid_ns(current);\n"
        "\tchar buffer[256];\n"
        "\tint ret = 0;\n\n"
        "#ifdef CONFIG_KSU\n"
        "\tksu_handle_sys_reboot(magic1, magic2, cmd, &arg);\n"
        "#endif\n",
        "ksu_handle_sys_reboot",
    )


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Apply KernelSU-Next manual hooks")
    parser.add_argument("kernel_source", help="Path to kernel source tree")
    parser.add_argument("ksu_dir", help="Path to KernelSU-Next directory")
    parser.add_argument("--susfs", action="store_true", help="Enable SUSFS defconfig options")
    args = parser.parse_args()

    kernel_dir = Path(args.kernel_source).resolve()
    ksu_dir = Path(args.ksu_dir).resolve()

    setup_driver_link(kernel_dir, ksu_dir)
    apply_manual_hooks(kernel_dir)

    cfg_lines = [
        "CONFIG_KSU=y",
        "CONFIG_KSU_MANUAL_HOOK=y",
        "# CONFIG_KSU_KPROBES_HOOK is not set",
        "# CONFIG_KSU_SYSCALL_TABLE_HOOK is not set",
    ]
    if args.susfs:
        cfg_lines.extend(
            [
                "CONFIG_KSU_SUSFS=y",
                "CONFIG_KSU_SUSFS_SUS_PATH=y",
                "CONFIG_KSU_SUSFS_SUS_MOUNT=y",
                "CONFIG_KSU_SUSFS_SUS_KSTAT=y",
                "CONFIG_KSU_SUSFS_TRY_UMOUNT=y",
                "CONFIG_KSU_SUSFS_SPOOF_UNAME=y",
                "CONFIG_KSU_SUSFS_ENABLE_LOG=y",
                "CONFIG_KSU_SUSFS_HIDE_KSU_SUSFS_SYMBOLS=y",
                "CONFIG_KSU_SUSFS_SPOOF_CMDLINE_OR_BOOTCONFIG=y",
                "CONFIG_KSU_SUSFS_OPEN_REDIRECT=y",
                "CONFIG_KSU_SUSFS_SUS_MAP=y",
                "# CONFIG_KSU_SUSFS_SUS_MEMFD is not set",
            ]
        )

    ensure_lines(kernel_dir / "arch/arm64/configs/nashc_defconfig", cfg_lines)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
