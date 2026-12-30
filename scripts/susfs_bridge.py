#!/usr/bin/env python3
"""Idempotently bridge SUSFS v2.2.0 into official KernelSU-Next (legacy branch)."""

from __future__ import annotations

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


def append_if_missing(path: Path, addition: str, marker: str) -> None:
    text = path.read_text(encoding="utf-8")
    if marker in text:
        print(f"[skip] {path.name}: already contains {marker}")
        return
    if not text.endswith("\n"):
        text += "\n"
    path.write_text(text + addition, encoding="utf-8")
    print(f"[ok]   {path.name}: appended {marker}")


SUSFS_KCONFIG_MENU = """menu "KernelSU - SUSFS"
config KSU_SUSFS
    bool "KernelSU addon - SUSFS"
    depends on KSU
    depends on THREAD_INFO_IN_TASK
    default y
    help
        Patch and Enable SUSFS to kernel with KernelSU.

config KSU_SUSFS_SUS_PATH
    bool "Enable to hide suspicious path (NOT recommended)"
    depends on KSU_SUSFS
    default y
    help
        - Allow hiding user-defined paths from various system calls.

config KSU_SUSFS_SUS_MOUNT
    bool "Enable to hide suspicious mounts"
    depends on KSU_SUSFS
    default y
    help
        - Allow hiding user-defined mount paths from /proc/self/[mounts|mountinfo|mountstat].

config KSU_SUSFS_SUS_KSTAT
    bool "Enable to spoof suspicious kstat"
    depends on KSU_SUSFS
    default y
    help
        - Allow spoofing the kstat of user-defined file/directory.

config KSU_SUSFS_TRY_UMOUNT
    bool "Enable to use ksu's try_umount"
    depends on KSU_SUSFS
    default y
    help
        - Allow using try_umount prior to ksu's default umount paths.

config KSU_SUSFS_SPOOF_UNAME
    bool "Enable to spoof uname"
    depends on KSU_SUSFS
    default y
    help
        - Allow spoofing the string returned by uname syscall.

config KSU_SUSFS_ENABLE_LOG
    bool "Enable logging susfs log to kernel"
    depends on KSU_SUSFS
    default y
    help
        - Allow logging susfs messages to kernel log.

config KSU_SUSFS_HIDE_KSU_SUSFS_SYMBOLS
    bool "Enable to automatically hide ksu and susfs symbols from /proc/kallsyms"
    depends on KSU_SUSFS
    default y
    help
        - Automatically hide ksu and susfs symbols from /proc/kallsyms.

config KSU_SUSFS_SPOOF_CMDLINE_OR_BOOTCONFIG
    bool "Enable to spoof /proc/bootconfig (gki) or /proc/cmdline (non-gki)"
    depends on KSU_SUSFS
    default y
    help
        - Spoof /proc/bootconfig or /proc/cmdline output.

config KSU_SUSFS_OPEN_REDIRECT
    bool "Enable to redirect a path to be opened with another path (experimental)"
    depends on KSU_SUSFS
    default y
    help
        - Allow redirecting a target path for processes with uid < 2000.

config KSU_SUSFS_SUS_MAP
    bool "Enable to hide mmapped real files from proc maps interfaces"
    depends on KSU_SUSFS
    default y
    help
        - Allow hiding mmapped real files from /proc/<pid>/[maps|smaps|smaps_rollup|map_files|mem|pagemap].

endmenu
"""

SUSFS_SELINUX_C = """
#ifdef CONFIG_KSU_SUSFS
#define KERNEL_INIT_DOMAIN "u:r:init:s0"
#define KERNEL_ZYGOTE_DOMAIN "u:r:zygote:s0"
#define KERNEL_PRIV_APP_DOMAIN "u:r:priv_app:s0:c512,c768"

u32 susfs_ksu_sid = 0;
u32 susfs_init_sid = 0;
u32 susfs_zygote_sid = 0;
u32 susfs_priv_app_sid = 0;

static inline void susfs_set_sid(const char *secctx_name, u32 *out_sid)
{
	int err;

	if (!secctx_name || !out_sid) {
		pr_err("secctx_name || out_sid is NULL\\n");
		return;
	}

	err = security_secctx_to_secid(secctx_name, strlen(secctx_name), out_sid);
	if (err) {
		pr_err("failed setting sid for secctx_name: %s, err: %d\\n", secctx_name, err);
		return;
	}
	pr_info("sid '%u' is set for secctx_name '%s'\\n", *out_sid, secctx_name);
}

bool susfs_is_sid_equal(const struct cred *cred, u32 sid2)
{
#if LINUX_VERSION_CODE < KERNEL_VERSION(6, 18, 0)
	const struct task_security_struct *tsec = selinux_cred(cred);
#else
	const struct cred_security_struct *tsec = selinux_cred(cred);
#endif
	if (!tsec) {
		return false;
	}
	return tsec->sid == sid2;
}

u32 susfs_get_sid_from_name(const char *secctx_name)
{
	u32 out_sid = 0;
	int err;

	if (!secctx_name) {
		pr_err("secctx_name is NULL\\n");
		return 0;
	}
	err = security_secctx_to_secid(secctx_name, strlen(secctx_name), &out_sid);
	if (err) {
		pr_err("failed getting sid from secctx_name: %s, err: %d\\n", secctx_name, err);
		return 0;
	}
	return out_sid;
}

u32 susfs_get_current_sid(void)
{
	return current_sid();
}

void susfs_set_zygote_sid(void)
{
	susfs_set_sid(KERNEL_ZYGOTE_DOMAIN, &susfs_zygote_sid);
}

bool susfs_is_current_zygote_domain(void)
{
	return unlikely(current_sid() == susfs_zygote_sid);
}

void susfs_set_ksu_sid(void)
{
	susfs_set_sid(KERNEL_SU_CONTEXT, &susfs_ksu_sid);
}

bool susfs_is_current_ksu_domain(void)
{
	return unlikely(current_sid() == susfs_ksu_sid);
}

void susfs_set_init_sid(void)
{
	susfs_set_sid(KERNEL_INIT_DOMAIN, &susfs_init_sid);
}

bool susfs_is_current_init_domain(void)
{
	return unlikely(current_sid() == susfs_init_sid);
}

void susfs_set_priv_app_sid(void)
{
	susfs_set_sid(KERNEL_PRIV_APP_DOMAIN, &susfs_priv_app_sid);
}
#endif // #ifdef CONFIG_KSU_SUSFS
"""

SUSFS_SUPERCALL_DISPATCH = """#ifdef CONFIG_KSU_SUSFS
	if (magic2 == SUSFS_MAGIC && current_uid().val == 0) {
#ifdef CONFIG_KSU_SUSFS_SUS_PATH
		if (cmd == CMD_SUSFS_ADD_SUS_PATH) {
			susfs_add_sus_path(arg);
			return 0;
		}
		if (cmd == CMD_SUSFS_ADD_SUS_PATH_LOOP) {
			susfs_add_sus_path_loop(arg);
			return 0;
		}
#endif
#ifdef CONFIG_KSU_SUSFS_SUS_MOUNT
		if (cmd == CMD_SUSFS_HIDE_SUS_MNTS_FOR_NON_SU_PROCS) {
			susfs_set_hide_sus_mnts_for_non_su_procs(arg);
			return 0;
		}
#endif
#ifdef CONFIG_KSU_SUSFS_SUS_KSTAT
		if (cmd == CMD_SUSFS_ADD_SUS_KSTAT) {
			susfs_add_sus_kstat(arg);
			return 0;
		}
		if (cmd == CMD_SUSFS_UPDATE_SUS_KSTAT) {
			susfs_update_sus_kstat(arg);
			return 0;
		}
		if (cmd == CMD_SUSFS_ADD_SUS_KSTAT_STATICALLY) {
			susfs_add_sus_kstat(arg);
			return 0;
		}
#endif
#ifdef CONFIG_KSU_SUSFS_TRY_UMOUNT
		if (cmd == CMD_SUSFS_ADD_TRY_UMOUNT) {
			susfs_add_try_umount(arg);
			return 0;
		}
#endif
#ifdef CONFIG_KSU_SUSFS_SPOOF_UNAME
		if (cmd == CMD_SUSFS_SET_UNAME) {
			susfs_set_uname(arg);
			return 0;
		}
#endif
#ifdef CONFIG_KSU_SUSFS_ENABLE_LOG
		if (cmd == CMD_SUSFS_ENABLE_LOG) {
			susfs_enable_log(arg);
			return 0;
		}
#endif
#ifdef CONFIG_KSU_SUSFS_SPOOF_CMDLINE_OR_BOOTCONFIG
		if (cmd == CMD_SUSFS_SET_CMDLINE_OR_BOOTCONFIG) {
			susfs_set_cmdline_or_bootconfig(arg);
			return 0;
		}
#endif
#ifdef CONFIG_KSU_SUSFS_OPEN_REDIRECT
		if (cmd == CMD_SUSFS_ADD_OPEN_REDIRECT) {
			susfs_add_open_redirect(arg);
			return 0;
		}
#endif
#ifdef CONFIG_KSU_SUSFS_SUS_MAP
		if (cmd == CMD_SUSFS_ADD_SUS_MAP) {
			susfs_add_sus_map(arg);
			return 0;
		}
#endif
		if (cmd == CMD_SUSFS_ENABLE_AVC_LOG_SPOOFING) {
			susfs_set_avc_log_spoofing(arg);
			return 0;
		}
		if (cmd == CMD_SUSFS_SHOW_ENABLED_FEATURES) {
			susfs_get_enabled_features(arg);
			return 0;
		}
		if (cmd == CMD_SUSFS_SHOW_VARIANT) {
			susfs_show_variant(arg);
			return 0;
		}
		if (cmd == CMD_SUSFS_SHOW_VERSION) {
			susfs_show_version(arg);
			return 0;
		}
		return 0;
	}
#endif // #ifdef CONFIG_KSU_SUSFS

"""


def apply_susfs_bridge(ksu_dir: Path) -> None:
    kdir = ksu_dir / "kernel"

    # 1. Kconfig
    replace_once(
        kdir / "Kconfig",
        "endchoice\n\nendmenu",
        f"endchoice\n\n{SUSFS_KCONFIG_MENU}\nendmenu",
        "config KSU_SUSFS",
    )

    # 2. Kbuild version banner
    replace_once(
        kdir / "Kbuild",
        "# Keep a new line here!! Because someone may append config",
        "## For susfs stuff ##\n"
        "ifeq ($(shell test -e $(srctree)/fs/susfs.c; echo $$?),0)\n"
        "$(eval SUSFS_VERSION=$(shell cat $(srctree)/include/linux/susfs.h | grep -E '^#define SUSFS_VERSION' | cut -d' ' -f3 | sed 's/\"//g'))\n"
        "$(info -- SUSFS_VERSION: $(SUSFS_VERSION))\n"
        "else\n"
        "$(info -- You have not integrated susfs in your kernel yet.)\n"
        "endif\n\n"
        "# Keep a new line here!! Because someone may append config",
        "SUSFS_VERSION",
    )

    # 3. core/init.c
    init_c = kdir / "core/init.c"
    replace_once(
        init_c,
        '#include "feature/selinux_hide.h"\n',
        '#include "feature/selinux_hide.h"\n'
        "#ifdef CONFIG_KSU_SUSFS\n"
        "#include <linux/susfs.h>\n"
        "#endif\n",
        "<linux/susfs.h>",
    )
    replace_once(
        init_c,
        "\t\tksu_throne_tracker_init();\n\n\t\tksu_ksud_init();\n",
        "\t\tksu_throne_tracker_init();\n\n"
        "#ifdef CONFIG_KSU_SUSFS\n"
        "\t\tsusfs_init();\n"
        "#endif\n\n"
        "\t\tksu_ksud_init();\n",
        "susfs_init();",
    )

    # 4. selinux/selinux.h, selinux/selinux.c, selinux/rules.c
    replace_once(
        kdir / "selinux/selinux.h",
        "extern u32 ksu_file_sid;\n\n#endif",
        "extern u32 ksu_file_sid;\n\n"
        "#ifdef CONFIG_KSU_SUSFS\n"
        "bool susfs_is_sid_equal(const struct cred *cred, u32 sid2);\n"
        "u32 susfs_get_sid_from_name(const char *secctx_name);\n"
        "u32 susfs_get_current_sid(void);\n"
        "void susfs_set_zygote_sid(void);\n"
        "bool susfs_is_current_zygote_domain(void);\n"
        "void susfs_set_ksu_sid(void);\n"
        "bool susfs_is_current_ksu_domain(void);\n"
        "void susfs_set_init_sid(void);\n"
        "bool susfs_is_current_init_domain(void);\n"
        "void susfs_set_priv_app_sid(void);\n"
        "#endif // #ifdef CONFIG_KSU_SUSFS\n\n"
        "#endif",
        "susfs_is_current_ksu_domain",
    )
    append_if_missing(
        kdir / "selinux/selinux.c",
        SUSFS_SELINUX_C,
        "susfs_is_current_ksu_domain",
    )
    replace_once(
        kdir / "selinux/rules.c",
        "out_reset_avc:\n\tsmp_mb();\n\treset_avc_cache();\n#endif\n}",
        "out_reset_avc:\n\tsmp_mb();\n\treset_avc_cache();\n"
        "#ifdef CONFIG_KSU_SUSFS\n"
        "\tsusfs_set_priv_app_sid();\n"
        "\tsusfs_set_init_sid();\n"
        "\tsusfs_set_ksu_sid();\n"
        "\tsusfs_set_zygote_sid();\n"
        "#endif\n"
        "#endif\n}",
        "susfs_set_zygote_sid",
    )

    # 5. supercall/supercall.c & supercall/dispatch.c
    supercall_c = kdir / "supercall/supercall.c"
    replace_once(
        supercall_c,
        '#include "sulog/event.h"\n',
        '#include "sulog/event.h"\n'
        "#ifdef CONFIG_KSU_SUSFS\n"
        "#include <linux/namei.h>\n"
        "#include <linux/susfs.h>\n"
        '#include "objsec.h"\n'
        "#endif\n",
        "<linux/susfs.h>",
    )
    replace_once(
        supercall_c,
        "\t// Check if this is a request to install KSU fd\n"
        "\tif (magic2 == KSU_INSTALL_MAGIC2) {",
        f"{SUSFS_SUPERCALL_DISPATCH}"
        "\t// Check if this is a request to install KSU fd\n"
        "\tif (magic2 == KSU_INSTALL_MAGIC2) {",
        "SUSFS_MAGIC",
    )

    dispatch_c = kdir / "supercall/dispatch.c"
    replace_once(
        dispatch_c,
        '#include "preinit/preinit.h"\n',
        '#include "preinit/preinit.h"\n'
        "#ifdef CONFIG_KSU_SUSFS\n"
        "#include <linux/susfs.h>\n"
        "#endif\n",
        "<linux/susfs.h>",
    )
    replace_once(
        dispatch_c,
        '\t\t\t\tpr_info("boot_complete triggered\\n");\n'
        "\t\t\t\ton_boot_completed();\n",
        '\t\t\t\tpr_info("boot_complete triggered\\n");\n'
        "\t\t\t\ton_boot_completed();\n"
        "#ifdef CONFIG_KSU_SUSFS\n"
        "\t\t\t\tsusfs_start_sdcard_monitor_fn();\n"
        "#endif\n",
        "susfs_start_sdcard_monitor_fn",
    )

    # 6. feature/kernel_umount.h & feature/kernel_umount.c
    replace_once(
        kdir / "feature/kernel_umount.h",
        "// Handler function to be called from setresuid hook\n"
        "int ksu_handle_umount(uid_t old_uid, uid_t new_uid);",
        "#if !defined(CONFIG_KSU_SUSFS) || !defined(CONFIG_KSU_SUSFS_TRY_UMOUNT)\n"
        "// Handler function to be called from setresuid hook\n"
        "int ksu_handle_umount(uid_t old_uid, uid_t new_uid);\n"
        "#endif",
        "CONFIG_KSU_SUSFS_TRY_UMOUNT",
    )
    umount_c = kdir / "feature/kernel_umount.c"
    replace_once(
        umount_c,
        "static bool ksu_kernel_umount_enabled = true;\n",
        "#ifndef CONFIG_KSU_SUSFS\n"
        "static bool ksu_kernel_umount_enabled = true;\n"
        "#else\n"
        "bool ksu_kernel_umount_enabled = true;\n"
        "#endif\n",
        "CONFIG_KSU_SUSFS",
    )
    replace_once(
        umount_c,
        "static void try_umount(const char *mnt, int flags)\n",
        "#if !defined(CONFIG_KSU_SUSFS) || !defined(CONFIG_KSU_SUSFS_TRY_UMOUNT)\n"
        "static void try_umount(const char *mnt, int flags)\n"
        "#else\n"
        "void try_umount(const char *mnt, int flags)\n"
        "#endif\n",
        "CONFIG_KSU_SUSFS_TRY_UMOUNT",
    )
    replace_once(
        umount_c,
        "struct umount_tw {\n",
        "#if !defined(CONFIG_KSU_SUSFS) || !defined(CONFIG_KSU_SUSFS_TRY_UMOUNT)\n"
        "struct umount_tw {\n",
        "#if !defined(CONFIG_KSU_SUSFS) || !defined(CONFIG_KSU_SUSFS_TRY_UMOUNT)\n"
        "struct umount_tw {",
    )
    # Guard only if not already wrapped by exact closing marker
    umount_text = umount_c.read_text(encoding="utf-8")
    close_anchor = "\treturn 0;\n}\n\nvoid __init ksu_kernel_umount_init(void)"
    close_marker = "#endif // susfs try_umount wrapper"
    if close_marker not in umount_text:
        if umount_text.count(close_anchor) != 1:
            raise RuntimeError(f"{umount_c}: could not wrap ksu_handle_umount cleanly")
        umount_c.write_text(
            umount_text.replace(
                close_anchor,
                f"\treturn 0;\n}}\n{close_marker}\n\nvoid __init ksu_kernel_umount_init(void)",
                1,
            ),
            encoding="utf-8",
        )
        print(f"[ok]   {umount_c.name}: wrapped ksu_handle_umount")

    # 7. hook/setuid_hook.c (keep upstream 2-arg signature & disable_seccomp())
    setuid_c = kdir / "hook/setuid_hook.c"
    replace_once(
        setuid_c,
        '#include "compat/kernel_compat.h"\n',
        '#include "compat/kernel_compat.h"\n'
        "#ifdef CONFIG_KSU_SUSFS\n"
        "#include <linux/workqueue.h>\n"
        "#include <linux/susfs_def.h>\n"
        '#include "selinux/selinux.h"\n\n'
        "static inline bool is_zygote_isolated_service_uid(uid_t uid)\n"
        "{\n"
        "    uid %= 100000;\n"
        "    return (uid >= 99000 && uid < 100000);\n"
        "}\n\n"
        "static inline bool is_zygote_normal_app_uid(uid_t uid)\n"
        "{\n"
        "    uid %= 100000;\n"
        "    return (uid >= 10000 && uid < 19999);\n"
        "}\n\n"
        "extern u32 susfs_zygote_sid;\n"
        "extern struct cred *ksu_cred;\n"
        "extern struct work_struct susfs_extra_works;\n\n"
        "struct susfs_handle_setuid_tw {\n"
        "    struct callback_head cb;\n"
        "};\n\n"
        "static void susfs_handle_setuid_tw_func(struct callback_head *cb)\n"
        "{\n"
        "    struct susfs_handle_setuid_tw *tw = container_of(cb, struct susfs_handle_setuid_tw, cb);\n"
        "    const struct cred *saved = override_creds(ksu_cred);\n\n"
        "    revert_creds(saved);\n"
        "    kfree(tw);\n"
        "}\n\n"
        "static void ksu_handle_extra_susfs_work(void)\n"
        "{\n"
        "    struct susfs_handle_setuid_tw *tw = kzalloc(sizeof(*tw), GFP_ATOMIC);\n"
        "    int err;\n\n"
        "    if (work_pending(&susfs_extra_works))\n"
        "        return;\n\n"
        "    schedule_work(&susfs_extra_works);\n\n"
        "    if (!tw) {\n"
        '        pr_err("susfs: No enough memory\\n");\n'
        "        return;\n"
        "    }\n\n"
        "    tw->cb.func = susfs_handle_setuid_tw_func;\n\n"
        "    err = task_work_add(current, &tw->cb, TWA_RESUME);\n"
        "    if (err) {\n"
        "        kfree(tw);\n"
        '        pr_err("susfs: Failed adding task_work susfs_handle_setuid_tw, err: %d\\n", err);\n'
        "    }\n"
        "}\n"
        "#ifdef CONFIG_KSU_SUSFS_TRY_UMOUNT\n"
        "extern void susfs_try_umount(uid_t uid);\n"
        "#endif\n"
        "#endif // #ifdef CONFIG_KSU_SUSFS\n",
        "ksu_handle_extra_susfs_work",
    )
    replace_once(
        setuid_c,
        '    pr_info("handle_setresuid from %d to %d\\n", old_uid, new_uid);\n',
        "#ifdef CONFIG_KSU_SUSFS\n"
        "    if (!susfs_is_sid_equal(current_cred(), susfs_zygote_sid)) {\n"
        "        return 0;\n"
        "    }\n"
        "#endif\n"
        "#ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n"
        "    if (is_zygote_isolated_service_uid(new_uid)) {\n"
        "        goto do_umount;\n"
        "    }\n"
        "#endif\n"
        '    pr_debug("handle_setresuid from %d to %d\\n", old_uid, new_uid);\n',
        "susfs_is_sid_equal(current_cred()",
    )
    replace_once(
        setuid_c,
        "    if (ksu_is_allow_uid_for_current(new_uid)) {\n",
        "#ifdef CONFIG_KSU_SUSFS\n"
        "    if (likely(is_zygote_normal_app_uid(new_uid) && ksu_uid_should_umount(new_uid))) {\n"
        "        goto do_umount;\n"
        "    }\n"
        "#endif\n\n"
        "    if (ksu_is_allow_uid_for_current(new_uid)) {\n",
        "is_zygote_normal_app_uid(new_uid) && ksu_uid_should_umount",
    )
    replace_once(
        setuid_c,
        "    // Handle kernel umount\n"
        "    ksu_handle_umount(old_uid, new_uid);\n\n"
        "    return 0;\n}",
        "#ifndef CONFIG_KSU_SUSFS\n"
        "    // Handle kernel umount\n"
        "    ksu_handle_umount(old_uid, new_uid);\n"
        "#endif\n"
        "    return 0;\n\n"
        "#ifdef CONFIG_KSU_SUSFS\n"
        "do_umount:\n"
        "#ifndef CONFIG_KSU_SUSFS_TRY_UMOUNT\n"
        "    ksu_handle_umount(old_uid, new_uid);\n"
        "#else\n"
        "    susfs_try_umount(new_uid);\n"
        "#endif\n"
        "    ksu_handle_extra_susfs_work();\n"
        "    susfs_set_current_proc_umounted();\n"
        "    return 0;\n"
        "#endif\n}",
        "susfs_set_current_proc_umounted",
    )
