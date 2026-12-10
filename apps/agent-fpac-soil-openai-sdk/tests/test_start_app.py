from types import SimpleNamespace

from scripts import start_app


def test_prepare_frontend_uses_prebuilt_assets_without_running_npm(monkeypatch, tmp_path):
    monkeypatch.setenv("FPAC_FRONTEND_PREBUILT", "1")

    def unexpected_npm_run(*args, **kwargs):
        raise AssertionError("npm must not run when frontend assets are prebuilt")

    monkeypatch.setattr(start_app.subprocess, "run", unexpected_npm_run)

    assert start_app.prepare_frontend(tmp_path)


def test_prepare_frontend_installs_and_builds_by_default(monkeypatch, tmp_path):
    monkeypatch.delenv("FPAC_FRONTEND_PREBUILT", raising=False)
    calls = []

    def npm_run(command, **kwargs):
        calls.append((command, kwargs["cwd"]))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(start_app.shutil, "which", lambda _: "npm")
    monkeypatch.setattr(start_app.subprocess, "run", npm_run)

    assert start_app.prepare_frontend(tmp_path)
    assert calls == [
        (["npm", "ci"], tmp_path),
        (["npm", "run", "build"], tmp_path),
    ]


def test_prepare_frontend_reports_npm_failure(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("FPAC_FRONTEND_PREBUILT", raising=False)
    monkeypatch.setattr(start_app.shutil, "which", lambda _: "npm")
    monkeypatch.setattr(
        start_app.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(returncode=1),
    )

    assert not start_app.prepare_frontend(tmp_path)
    assert "npm ci failed with exit code 1." in capsys.readouterr().out


def test_ui_only_starts_frontend_without_backend(monkeypatch, tmp_path):
    manager = start_app.ProcessManager(ui_only=True)
    calls = []

    class Process:
        pid = 123
        returncode = 1

        def poll(self):
            return self.returncode

        def terminate(self):
            pass

        def wait(self, timeout=None):
            return self.returncode

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(start_app, "load_dotenv", lambda **_: None)
    monkeypatch.setattr(manager, "check_ports", lambda: None)
    monkeypatch.setattr(start_app, "prepare_frontend", lambda _: True)
    monkeypatch.setattr(start_app.shutil, "which", lambda _: "npm")

    def start_process(cmd, *args, **kwargs):
        calls.append(cmd)
        manager.failed.set()
        return Process()

    monkeypatch.setattr(manager, "start_process", start_process)

    assert manager.run() == 1
    assert calls == [["npm", "run", "start"]]
    assert not (tmp_path / "backend.log").exists()
