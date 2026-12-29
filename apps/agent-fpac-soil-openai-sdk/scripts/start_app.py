#!/usr/bin/env python3
"""
Start script for running frontend and backend processes concurrently.

Requirements:
1. Not reporting ready until BOTH frontend and backend processes are ready
2. Exiting as soon as EITHER process fails
3. Printing error logs if either process fails

Usage:
    start-app [OPTIONS]

All options are passed through to the backend server (start-server).
See 'uv run start-server --help' for available options.
"""

import argparse
import contextlib
import hashlib
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
from pathlib import Path

# Install crash/hang/exception diagnostics as early as possible so failures in
# this orchestrator (and surfaced from the backend) land in the Apps log stream.
try:
    from scripts.app_diagnostics import install_diagnostics
except ImportError:  # when run outside the scripts package
    from app_diagnostics import install_diagnostics
install_diagnostics()

from dotenv import load_dotenv

# Readiness patterns
BACKEND_READY = [r"Uvicorn running on", r"Application startup complete", r"Started server process"]
FRONTEND_READY = [r"Server is running on http://localhost"]


def configure_console_output():
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(errors="replace")


def terminate_process_tree(process):
    if process.poll() is None:
        if os.name == "nt":
            result = subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if result.returncode != 0 and process.poll() is None:
                print(
                    f"WARNING: Could not terminate process tree for PID {process.pid} "
                    f"(taskkill exit code {result.returncode}); terminating the parent process."
                )
                process.terminate()
        else:
            process.terminate()

    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()


def frontend_dependency_fingerprint(frontend_dir: Path) -> str:
    """Hash the frontend lockfile and workspace manifests that determine installed dependencies."""
    manifest_paths = [
        frontend_dir / "package.json",
        frontend_dir / "package-lock.json",
        *frontend_dir.glob("client/package.json"),
        *frontend_dir.glob("server/package.json"),
        *frontend_dir.glob("packages/*/package.json"),
    ]
    fingerprint = hashlib.sha256()
    for path in sorted(manifest_paths):
        if path.is_file():
            fingerprint.update(path.relative_to(frontend_dir).as_posix().encode("utf-8"))
            fingerprint.update(b"\0")
            fingerprint.update(path.read_bytes())
            fingerprint.update(b"\0")
    return fingerprint.hexdigest()


def frontend_dependencies_need_install(frontend_dir: Path) -> bool:
    fingerprint_file = frontend_dir / "node_modules" / ".fpac-soil-mcp-dependencies.sha256"
    if not fingerprint_file.is_file():
        return True
    return fingerprint_file.read_text(encoding="utf-8").strip() != frontend_dependency_fingerprint(
        frontend_dir
    )


def prepare_frontend(frontend_dir: Path) -> bool:
    """Install and build the frontend unless an image already contains its assets."""
    if os.environ.get("FPAC_FRONTEND_PREBUILT", "").strip() == "1":
        print("Using prebuilt frontend assets.")
        return True

    npm = shutil.which("npm") or "npm"
    if frontend_dependencies_need_install(frontend_dir):
        print("Running npm ci...")
        result = subprocess.run(  # nosemgrep: dangerous-subprocess-use-audit
            [npm, "ci"], check=False, cwd=frontend_dir
        )
        if result.returncode != 0:
            print(f"npm ci failed with exit code {result.returncode}.")
            return False
        fingerprint_file = frontend_dir / "node_modules" / ".fpac-soil-mcp-dependencies.sha256"
        fingerprint_file.parent.mkdir(parents=True, exist_ok=True)
        fingerprint_file.write_text(frontend_dependency_fingerprint(frontend_dir), encoding="utf-8")
    else:
        print("Skipping npm ci; frontend dependencies are up to date.")

    print("Running npm build...")
    result = subprocess.run(  # nosemgrep: dangerous-subprocess-use-audit
        [npm, "run", "build"], check=False, cwd=frontend_dir
    )
    if result.returncode != 0:
        print(f"npm build failed with exit code {result.returncode}.")
        return False
    return True


def check_port_available(port: int) -> bool:
    """Check if a port is available (nothing is actively listening on it)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            s.connect(("localhost", port))
        return False  # Something is listening
    except (ConnectionRefusedError, OSError):
        return True  # Nothing listening = available


class ProcessManager:
    def __init__(self, port=8000, no_ui=False, ui_only=False, screening=False):
        self.backend_process = None
        self.screening_process = None
        self.frontend_process = None
        self.backend_ready = False
        self.screening_ready = False
        self.frontend_ready = False
        self.failed = threading.Event()
        self.backend_log = None
        self.screening_log = None
        self.frontend_log = None
        self.log_files = contextlib.ExitStack()
        self.port = port
        self.no_ui = no_ui
        self.ui_only = ui_only
        self.screening = screening

    @staticmethod
    def frontend_port():
        return int(os.environ.get("CHAT_APP_PORT", os.environ.get("PORT", "3000")))

    def check_ports(self):
        """Check that required ports are available before starting processes."""
        backend_port = self.port

        errors = []
        if (not self.ui_only or self.screening) and not check_port_available(backend_port):
            service_name = "screening API" if self.screening else "backend"
            errors.append(
                f"Port {backend_port} ({service_name}) is already in use.\n"
                f"  To free it: lsof -ti :{backend_port} | xargs kill -9"
            )

        if not self.no_ui:
            frontend_port = self.frontend_port()

            if (not self.ui_only or self.screening) and backend_port == frontend_port:
                service_name = "screening API" if self.screening else "backend"
                print(
                    f"ERROR: The {service_name} and frontend are both configured to use port {backend_port}."
                )
                print("  Set CHAT_APP_PORT in .env to a different port (e.g., CHAT_APP_PORT=3000).")
                sys.exit(1)

            if not check_port_available(frontend_port):
                port_source = (
                    "CHAT_APP_PORT"
                    if os.environ.get("CHAT_APP_PORT")
                    else "PORT"
                    if os.environ.get("PORT")
                    else "default"
                )
                errors.append(
                    f"Port {frontend_port} (frontend, source: {port_source}) is already in use.\n"
                    f"  To free it: lsof -ti :{frontend_port} | xargs kill -9\n"
                    f"  Or set a different port: CHAT_APP_PORT=<port> in .env"
                )

        if errors:
            print("ERROR: Port(s) already in use:\n")
            for error in errors:
                print(f"  {error}\n")
            sys.exit(1)

    def monitor_process(self, process, name, log_file, patterns):
        is_ready = False
        try:
            for line in iter(process.stdout.readline, ""):
                if not line:
                    break

                line = line.rstrip()
                log_file.write(line + "\n")
                print(f"[{name}] {line}")

                # Check readiness
                if not is_ready and any(re.search(p, line, re.IGNORECASE) for p in patterns):
                    is_ready = True
                    if name == "backend":
                        self.backend_ready = True
                    elif name == "screening":
                        self.screening_ready = True
                    else:
                        self.frontend_ready = True
                    print(f"✓ {name.capitalize()} is ready!")

                    if self.no_ui and self.backend_ready:
                        print("\n" + "=" * 50)
                        print("✓ Backend is ready! (running without UI)")
                        print(f"✓ API available at http://localhost:{self.port}")
                        print("=" * 50 + "\n")
                    elif (
                        self.ui_only
                        and self.frontend_ready
                        and (not self.screening or self.screening_ready)
                    ):
                        print("\n" + "=" * 50)
                        if self.screening:
                            print(
                                "✓ Frontend and screening API are ready! (no model or chat agent)"
                            )
                        else:
                            print("✓ Frontend is ready! (running without agent backend)")
                        print(f"✓ Open the UI at http://localhost:{self.frontend_port()}")
                        print("=" * 50 + "\n")
                    elif self.backend_ready and self.frontend_ready:
                        print("\n" + "=" * 50)
                        print("✓ Both frontend and backend are ready!")
                        print(f"✓ Open the frontend at http://localhost:{self.frontend_port()}")
                        print("=" * 50 + "\n")

            process.wait()
            if process.returncode != 0:
                self.failed.set()

        except Exception as e:
            print(f"Error monitoring {name}: {e}")
            self.failed.set()

    def start_process(self, cmd, name, log_file, patterns, cwd=None, env=None):
        print(f"Starting {name}...")
        # cmd is always an argument list built by this script (never shell=True)
        process = subprocess.Popen(  # nosemgrep: dangerous-subprocess-use-audit
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            cwd=cwd,
            env=env,
        )

        thread = threading.Thread(
            target=self.monitor_process, args=(process, name, log_file, patterns), daemon=True
        )
        thread.start()
        return process

    def print_logs(self, log_path):
        print(f"\nLast 50 lines of {log_path}:")
        print("-" * 40)
        try:
            lines = Path(log_path).read_text(encoding="utf-8", errors="replace").splitlines()
            print("\n".join(lines[-50:]))
        except FileNotFoundError:
            print(f"(no {log_path} found)")
        print("-" * 40)

    def cleanup(self):
        print("\n" + "=" * 42)
        if self.ui_only or self.no_ui:
            print("Shutting down...")
        else:
            print("Shutting down both processes...")
        print("=" * 42)

        for proc in [self.backend_process, self.screening_process, self.frontend_process]:
            if proc:
                terminate_process_tree(proc)

        self.log_files.close()

    def run(self, backend_args=None):
        configure_console_output()
        caller_api_proxy = os.environ.get("API_PROXY")
        load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env", override=True)
        if self.screening and not os.environ.get("FPAC_MCP_URL", "").strip():
            print("ERROR: UI screening mode requires FPAC_MCP_URL for the local MCP server.")
            return 2
        if not os.environ.get("DATABRICKS_APP_NAME"):
            self.check_ports()

        frontend_dir = Path(__file__).parent.parent / "frontend"
        if self.ui_only and not (frontend_dir / "package.json").is_file():
            print(f"ERROR: Frontend package not found at {frontend_dir}.")
            return 1
        if not self.no_ui and not self.ui_only and not (frontend_dir / "package.json").is_file():
            print(f"WARNING: Frontend package not found at {frontend_dir}; running backend only.")
            self.no_ui = True

        if not self.no_ui and not self.ui_only:
            os.environ["API_PROXY"] = f"http://localhost:{self.port}/invocations"

        # Open log files
        if not self.ui_only:
            self.backend_log = self.log_files.enter_context(
                open("backend.log", "w", buffering=1, encoding="utf-8", errors="replace")
            )
        if self.screening:
            self.screening_log = self.log_files.enter_context(
                open("screening.log", "w", buffering=1, encoding="utf-8", errors="replace")
            )
        if not self.no_ui:
            self.frontend_log = self.log_files.enter_context(
                open("frontend.log", "w", buffering=1, encoding="utf-8", errors="replace")
            )

        try:
            if not self.ui_only:
                # Build backend command, passing through all arguments
                backend_cmd = ["uv", "run", "start-server"]
                if backend_args:
                    backend_cmd.extend(backend_args)

                self.backend_process = self.start_process(
                    backend_cmd, "backend", self.backend_log, BACKEND_READY
                )
            elif self.screening:
                screening_env = {**os.environ, "FPAC_LOCAL_DEV": "1"}
                self.screening_process = self.start_process(
                    [
                        "uv",
                        "run",
                        "python",
                        "-m",
                        "agent_server.screening_server",
                        "--port",
                        str(self.port),
                    ],
                    "screening",
                    self.screening_log,
                    BACKEND_READY,
                    env=screening_env,
                )

            if not self.no_ui:
                if not prepare_frontend(frontend_dir):
                    return 1

                # npm may be a .cmd shim on Windows; resolve it without a shell.
                npm = shutil.which("npm") or "npm"
                frontend_env = {**os.environ, "NODE_ENV": "production"}
                if self.ui_only:
                    frontend_env["FPAC_LOCAL_UI_AUTH"] = "1"
                    if caller_api_proxy is not None:
                        frontend_env["API_PROXY"] = caller_api_proxy
                if self.screening:
                    frontend_env["FPAC_SCREENING_API_PROXY"] = f"http://127.0.0.1:{self.port}"
                self.frontend_process = self.start_process(
                    [npm, "run", "start"],
                    "frontend",
                    self.frontend_log,
                    FRONTEND_READY,
                    cwd=frontend_dir,
                    env=frontend_env,
                )

                if self.ui_only:
                    if self.screening:
                        print(
                            "\nMonitoring screening API and frontend "
                            f"(PIDs: {self.screening_process.pid}, {self.frontend_process.pid})\n"
                        )
                    else:
                        print(f"\nMonitoring frontend process (PID: {self.frontend_process.pid})\n")
                else:
                    print(
                        f"\nMonitoring processes (Backend PID: {self.backend_process.pid}, Frontend PID: {self.frontend_process.pid})\n"
                    )
            else:
                print(f"\nMonitoring backend process (PID: {self.backend_process.pid})\n")

            # Wait for failure
            while not self.failed.wait(timeout=0.1):
                for process in (
                    self.backend_process,
                    self.screening_process,
                    self.frontend_process,
                ):
                    if process and process.poll() is not None:
                        self.failed.set()
                        break

            # Determine which failed
            if self.screening_process and self.screening_process.poll() is not None:
                failed_name = "screening"
                failed_proc = self.screening_process
            elif self.backend_process and self.backend_process.poll() is not None:
                failed_name = "backend"
                failed_proc = self.backend_process
            else:
                failed_name = "frontend"
                failed_proc = self.frontend_process
            exit_code = failed_proc.returncode if failed_proc else 1

            print(
                f"\n{'=' * 42}\nERROR: {failed_name} process exited with code {exit_code}\n{'=' * 42}"
            )
            if not self.ui_only:
                self.print_logs("backend.log")
            if self.screening:
                self.print_logs("screening.log")
            if not self.no_ui:
                self.print_logs("frontend.log")
            return exit_code

        except KeyboardInterrupt:
            print("\nInterrupted")
            return 0

        finally:
            self.cleanup()


def main():
    parser = argparse.ArgumentParser(
        description="Start agent frontend and backend",
        usage="%(prog)s [OPTIONS]\n\nBackend options are passed through to start-server. "
        "Use 'uv run start-server --help' for available options. "
        "With --ui-only --screening, --port selects the screening API port.",
    )
    parser.add_argument(
        "--no-ui",
        action="store_true",
        help="Run backend only, skip frontend UI",
    )
    parser.add_argument(
        "--ui-only",
        action="store_true",
        help="Run the frontend without starting the agent backend",
    )
    parser.add_argument(
        "--screening",
        action="store_true",
        help="With --ui-only, also run the model-free AOI screening API",
    )
    args, backend_args = parser.parse_known_args()
    if args.no_ui and args.ui_only:
        parser.error("--no-ui and --ui-only cannot be used together")
    if args.screening and not args.ui_only:
        parser.error("--screening requires --ui-only")

    # Extract port from backend_args if specified
    port = 8000
    for i, arg in enumerate(backend_args):
        if arg == "--port" and i + 1 < len(backend_args):
            try:
                port = int(backend_args[i + 1])
            except ValueError:
                pass
            break

    sys.exit(
        ProcessManager(
            port=port,
            no_ui=args.no_ui,
            ui_only=args.ui_only,
            screening=args.screening,
        ).run(backend_args)
    )


if __name__ == "__main__":
    main()
