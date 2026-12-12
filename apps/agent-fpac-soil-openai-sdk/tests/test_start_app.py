import json
from io import BytesIO, StringIO, TextIOWrapper
from pathlib import Path
from types import SimpleNamespace

from scripts import start_app


def write_frontend_manifests(frontend_dir, version):
    (frontend_dir / "package-lock.json").write_text(f'{{"lockVersion":"{version}"}}')
    (frontend_dir / "package.json").write_text('{"workspaces":["client","server","packages/*"]}')
    (frontend_dir / "client").mkdir(exist_ok=True)
    (frontend_dir / "client" / "package.json").write_text(
        f'{{"name":"client","version":"{version}"}}'
    )


def test_frontend_start_script_uses_cross_platform_command():
    package_json = Path(__file__).parents[1] / "frontend" / "server" / "package.json"
    start_script = json.loads(package_json.read_text())["scripts"]["start"]

    assert start_script == (
        "node --env-file-if-exists ../.env "
        "-e \"process.env.NODE_ENV='production'; import('./dist/index.mjs')\""
    )


def test_start_process_decodes_utf8_output(monkeypatch):
    popen_kwargs = {}

    def popen(*args, **kwargs):
        popen_kwargs.update(kwargs)
        return SimpleNamespace(stdout=object(), pid=123)

    class Thread:
        def __init__(self, *args, **kwargs):
            pass

        def start(self):
            pass

    monkeypatch.setattr(start_app.subprocess, "Popen", popen)
    monkeypatch.setattr(start_app.threading, "Thread", Thread)

    start_app.ProcessManager().start_process(["npm"], "frontend", None, [])

    assert popen_kwargs["encoding"] == "utf-8"
    assert popen_kwargs["errors"] == "replace"


def test_console_output_replaces_unencodable_characters(monkeypatch):
    buffer = BytesIO()
    stream = TextIOWrapper(buffer, encoding="cp1252")
    monkeypatch.setattr(start_app.sys, "stdout", stream)

    start_app.configure_console_output()
    print("📡", file=start_app.sys.stdout)
    stream.flush()

    assert buffer.getvalue().decode("cp1252").strip() == "?"


def test_cleanup_terminates_windows_process_tree(monkeypatch):
    calls = []
    process = SimpleNamespace(
        pid=123,
        poll=lambda: None,
        wait=lambda timeout: 0,
        terminate=lambda: None,
        kill=lambda: None,
    )
    manager = start_app.ProcessManager(ui_only=True)
    manager.frontend_process = process
    monkeypatch.setattr(start_app.os, "name", "nt")
    monkeypatch.setattr(
        start_app.subprocess,
        "run",
        lambda command, **kwargs: calls.append(command) or SimpleNamespace(returncode=0),
    )

    manager.cleanup()

    assert calls == [["taskkill", "/PID", "123", "/T", "/F"]]


def test_prepare_frontend_uses_prebuilt_assets_without_running_npm(monkeypatch, tmp_path):
    monkeypatch.setenv("FPAC_FRONTEND_PREBUILT", "1")

    def unexpected_npm_run(*args, **kwargs):
        raise AssertionError("npm must not run when frontend assets are prebuilt")

    monkeypatch.setattr(start_app.subprocess, "run", unexpected_npm_run)

    assert start_app.prepare_frontend(tmp_path)


def test_prepare_frontend_installs_and_builds_by_default(monkeypatch, tmp_path):
    monkeypatch.delenv("FPAC_FRONTEND_PREBUILT", raising=False)
    write_frontend_manifests(tmp_path, "1")
    calls = []

    def npm_run(command, **kwargs):
        calls.append((command, kwargs["cwd"]))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(start_app.shutil, "which", lambda _: "npm")
    monkeypatch.setattr(start_app.subprocess, "run", npm_run)

    assert start_app.prepare_frontend(tmp_path)
    assert start_app.prepare_frontend(tmp_path)
    assert calls == [
        (["npm", "ci"], tmp_path),
        (["npm", "run", "build"], tmp_path),
        (["npm", "run", "build"], tmp_path),
    ]


def test_prepare_frontend_reinstalls_when_dependency_manifests_change(monkeypatch, tmp_path):
    monkeypatch.delenv("FPAC_FRONTEND_PREBUILT", raising=False)
    write_frontend_manifests(tmp_path, "1")
    calls = []

    def npm_run(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(start_app.shutil, "which", lambda _: "npm")
    monkeypatch.setattr(start_app.subprocess, "run", npm_run)

    assert start_app.prepare_frontend(tmp_path)
    write_frontend_manifests(tmp_path, "2")
    assert start_app.prepare_frontend(tmp_path)
    assert calls == [
        ["npm", "ci"],
        ["npm", "run", "build"],
        ["npm", "ci"],
        ["npm", "run", "build"],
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


def test_ui_only_starts_frontend_without_starting_agent_backend(monkeypatch, tmp_path):
    manager = start_app.ProcessManager(ui_only=True)
    calls = []
    console_buffer = BytesIO()
    console = TextIOWrapper(console_buffer, encoding="cp1252")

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

    def load_dotenv_with_proxy(**_):
        start_app.os.environ["API_PROXY"] = "http://dotenv:8000/invocations"

    monkeypatch.setattr(start_app, "load_dotenv", load_dotenv_with_proxy)
    monkeypatch.setattr(manager, "check_ports", lambda: None)
    monkeypatch.setattr(start_app, "prepare_frontend", lambda _: True)
    monkeypatch.setattr(start_app.shutil, "which", lambda _: "npm")
    monkeypatch.setattr(start_app, "terminate_process_tree", lambda _: None)
    monkeypatch.setattr(start_app.sys, "stdout", console)
    monkeypatch.setenv("API_PROXY", "http://127.0.0.1:8000/invocations")
    monkeypatch.delenv("FPAC_LOCAL_DEV", raising=False)

    def start_process(cmd, name, log_file, patterns, **kwargs):
        calls.append((cmd, kwargs))
        manager.monitor_process(
            SimpleNamespace(
                stdout=StringIO("Frontend started 📡\n"),
                wait=lambda: 0,
                returncode=0,
            ),
            name,
            log_file,
            patterns,
        )
        manager.failed.set()
        return Process()

    monkeypatch.setattr(manager, "start_process", start_process)

    assert manager.run() == 1
    assert calls[0][0] == ["npm", "run", "start"]
    assert calls[0][1]["env"]["NODE_ENV"] == "production"
    assert calls[0][1]["env"]["FPAC_LOCAL_UI_AUTH"] == "1"
    assert calls[0][1]["env"]["API_PROXY"] == "http://127.0.0.1:8000/invocations"
    assert "FPAC_LOCAL_DEV" not in calls[0][1]["env"]
    assert not (tmp_path / "backend.log").exists()
    assert "Frontend started 📡" in (tmp_path / "frontend.log").read_text(encoding="utf-8")
    console.flush()
    assert "Frontend started ?" in console_buffer.getvalue().decode("cp1252")


def test_ui_screening_starts_screen_service_and_frontend_only(monkeypatch, tmp_path):
    manager = start_app.ProcessManager(ui_only=True, screening=True)
    calls = []
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(start_app, "load_dotenv", lambda **_: None)
    monkeypatch.setattr(manager, "check_ports", lambda: None)
    monkeypatch.setattr(start_app, "prepare_frontend", lambda _: True)
    monkeypatch.setattr(start_app.shutil, "which", lambda _: "npm")
    monkeypatch.setattr(start_app, "terminate_process_tree", lambda _: None)
    monkeypatch.setenv("FPAC_MCP_URL", "http://127.0.0.1:8001/mcp")
    monkeypatch.delenv("API_PROXY", raising=False)
    monkeypatch.delenv("FPAC_LOCAL_DEV", raising=False)

    def start_process(cmd, name, log_file, patterns, **kwargs):
        calls.append((cmd, name, kwargs))
        process = SimpleNamespace(pid=len(calls), returncode=1, poll=lambda: 1)
        if name == "frontend":
            manager.failed.set()
        return process

    monkeypatch.setattr(manager, "start_process", start_process)

    assert manager.run() == 1

    assert [call[0] for call in calls] == [
        [
            "uv",
            "run",
            "python",
            "-m",
            "agent_server.screening_server",
            "--port",
            "8000",
        ],
        ["npm", "run", "start"],
    ]
    assert calls[0][2]["env"]["FPAC_LOCAL_DEV"] == "1"
    assert calls[0][2]["env"]["FPAC_MCP_URL"] == "http://127.0.0.1:8001/mcp"
    assert calls[1][2]["env"]["FPAC_SCREENING_API_PROXY"] == "http://127.0.0.1:8000"
    assert "API_PROXY" not in calls[1][2]["env"]
    assert not (tmp_path / "backend.log").exists()
    assert (tmp_path / "screening.log").is_file()


def test_ui_screening_requires_explicit_local_mcp_url(monkeypatch, tmp_path, capsys):
    manager = start_app.ProcessManager(ui_only=True, screening=True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(start_app, "load_dotenv", lambda **_: None)
    monkeypatch.delenv("FPAC_MCP_URL", raising=False)

    assert manager.run() == 2
    assert "requires FPAC_MCP_URL" in capsys.readouterr().out
    assert not (tmp_path / "screening.log").exists()
