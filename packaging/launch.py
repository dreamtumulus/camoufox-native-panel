"""PyInstaller entry point: double-click opens the native desktop window."""
if __name__ == "__main__":
    # PyInstaller's override routes worker/resource-tracker invocations away
    # from desktop startup. Dependencies can spawn these helpers on macOS too.
    from multiprocessing import freeze_support

    freeze_support()

    import sys

    if sys.argv[1:2] == ["--engine-host"]:
        from camoufox_pm.automation.host import host_main

        raise SystemExit(host_main(sys.argv[2:]))

    if sys.argv[1:2] == ["--engine-launch"]:
        from camoufox_pm.automation.host import launch_main

        raise SystemExit(launch_main(sys.argv[2]))

    if sys.argv[1:3] in (
        ["-m", "camoufox.host_rendering"],
        ["-m", "camoucat.host_rendering"],
        ["-m", "camoucore.camoucat.host_rendering"],
    ):
        # Camoufox probes the host GPU through one of the module names above (request on
        # stdin, answer on stdout). Frozen, sys.executable is this app: without this branch each probe opened
        # a second desktop window and the browser launch waited for the probe to time out.
        import runpy

        module = sys.argv[2]
        sys.argv = [sys.argv[0]]
        runpy.run_module(module, run_name="__main__", alter_sys=True)
        raise SystemExit(0)

    if sys.argv[1:] == ["--sync-recovery-verify"]:
        from camoufox_pm.sync.recovery import recovery_worker_main

        raise SystemExit(recovery_worker_main())

    from camoufox_pm.desktop import finish_packaged_desktop, main

    main()
    finish_packaged_desktop()
