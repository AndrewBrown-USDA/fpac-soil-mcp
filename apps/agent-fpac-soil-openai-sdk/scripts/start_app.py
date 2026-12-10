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


def prepare_frontend(frontend_dir: Path) -> bool:
    """Install and build the frontend unless an image already contains its assets."""
    if os.environ.get("FPAC_FRONTEND_PREBUILT", "").strip() == "1":
        print("Using prebuilt frontend assets.")
        return True

    npm = shutil.which("npm") or "npm"
    for args, desc in [(["ci"], "ci"), (["run", "build"], "build")]:
        print(f"Running npm {desc}...")
        result = subprocess.run(  # nosemgrep: dangerous-subprocess-use-audit
            [npm, *args], check=False, cwd=frontend_dir
        )
        if result.returncode != 0:
            print(f"npm {desc} failed with exit code {result.returncode}.")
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
    def __init__(self, port=8000, no_ui=False, ui_only=False):
        self.backend_process = None
        self.frontend_process = None
        self.backend_ready = False
        self.frontend_ready = False
        self.failed = threading.Event()
        self.backend_log = None
        self.frontend_log = None
        self.log_files = contextlib.ExitStack()
        self.port = port
        self.no_ui = no_ui
        self.ui_only = ui_only

    @staticmethod
    def frontend_port():
        return int(os.environ.get("CHAT_APP_PORT", os.environ.get("PORT", "3000")))

    def check_ports(self):
        """Check that required ports are available before starting processes."""
        backend_port = self.port

        errors = []
        if not self.ui_only and not check_port_available(backend_port):
            errors.append(
                f"Port {backend_port} (backend) is already in use.\n"
                f"  To free it: lsof -ti :{backend_port} | xargs kill -9"
            )

        if not self.no_ui:
            frontend_port = self.frontend_port()

            if not self.ui_only and backend_port == frontend_port:
                print(
                    f"ERROR: Backend and frontend are both configured to use port {backend_port}."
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
                    else:
                        self.frontend_ready = True
                    print(f"✓ {name.capitalize()} is ready!")

                    if self.no_ui and self.backend_ready:
                        print("\n" + "=" * 50)
                        print("✓ Backend is ready! (running without UI)")
                        print(f"✓ API available at http://localhost:{self.port}")
                        print("=" * 50 + "\n")
                    elif self.ui_only and self.frontend_ready:
                        print("\n" + "=" * 50)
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

    def start_process(self, cmd, name, log_file, patterns, cwd=None):
        print(f"Starting {name}...")
        # cmd is always an argument list built by this script (never shell=True)
        process = subprocess.Popen(  # nosemgrep: dangerous-subprocess-use-audit
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, cwd=cwd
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
            lines = Path(log_path).read_text().splitlines()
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

        for proc in [self.backend_process, self.frontend_process]:
            if proc:
                try:
                    proc.terminate()
                    proc.wait(timeout=5)
                except (subprocess.TimeoutExpired, Exception):
                    proc.kill()

        self.log_files.close()

    def run(self, backend_args=None):
        load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env", override=True)
        if not os.environ.get("DATABRICKS_APP_NAME"):
            self.check_ports()

        frontend_dir = Path(__file__).parent.parent / "frontend"
        if self.ui_only and not (frontend_dir / "package.json").is_file():
            print(f"ERROR: Frontend package not found at {frontend_dir}.")
            return 1
        if not self.no_ui and not self.ui_only and not (frontend_dir / "package.json").is_file():
            print(f"WARNING: Frontend package not found at {frontend_dir}; running backend only.")
            self.no_ui = True

        if self.ui_only:
            os.environ.pop("API_PROXY", None)
        elif not self.no_ui:
            os.environ["API_PROXY"] = f"http://localhost:{self.port}/invocations"

        # Open log files
        if not self.ui_only:
            self.backend_log = self.log_files.enter_context(open("backend.log", "w", buffering=1))
        if not self.no_ui:
            self.frontend_log = self.log_files.enter_context(open("frontend.log", "w", buffering=1))

        try:
            if not self.ui_only:
                # Build backend command, passing through all arguments
                backend_cmd = ["uv", "run", "start-server"]
                if backend_args:
                    backend_cmd.extend(backend_args)

                self.backend_process = self.start_process(
                    backend_cmd, "backend", self.backend_log, BACKEND_READY
                )

            if not self.no_ui:
                if not prepare_frontend(frontend_dir):
                    return 1

                # npm may be a .cmd shim on Windows; resolve it without a shell.
                npm = shutil.which("npm") or "npm"
                self.frontend_process = self.start_process(
                    [npm, "run", "start"],
                    "frontend",
                    self.frontend_log,
                    FRONTEND_READY,
                    cwd=frontend_dir,
                )

                if self.ui_only:
                    print(f"\nMonitoring frontend process (PID: {self.frontend_process.pid})\n")
                else:
                    print(
                        f"\nMonitoring processes (Backend PID: {self.backend_process.pid}, Frontend PID: {self.frontend_process.pid})\n"
                    )
            else:
                print(f"\nMonitoring backend process (PID: {self.backend_process.pid})\n")

            # Wait for failure
            while not self.failed.wait(timeout=0.1):
                if self.backend_process and self.backend_process.poll() is not None:
                    self.failed.set()
                    break
                if (
                    not self.no_ui
                    and self.frontend_process
                    and self.frontend_process.poll() is not None
                ):
                    self.failed.set()
                    break

            # Determine which failed
            if self.ui_only:
                failed_name = "frontend"
                failed_proc = self.frontend_process
            elif self.no_ui or self.backend_process.poll() is not None:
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
        "Use 'uv run start-server --help' for available options.",
    )
    parser.add_argument(
        "--no-ui",
        action="store_true",
        help="Run backend only, skip frontend UI",
    )
    parser.add_argument(
        "--ui-only",
        action="store_true",
        help="Run the frontend only; agent and backend API requests are unavailable",
    )
    args, backend_args = parser.parse_known_args()
    if args.no_ui and args.ui_only:
        parser.error("--no-ui and --ui-only cannot be used together")

    # Extract port from backend_args if specified
    port = 8000
    for i, arg in enumerate(backend_args):
        if arg == "--port" and i + 1 < len(backend_args):
            try:
                port = int(backend_args[i + 1])
            except ValueError:
                pass
            break

    sys.exit(ProcessManager(port=port, no_ui=args.no_ui, ui_only=args.ui_only).run(backend_args))


if __name__ == "__main__":
    main()
