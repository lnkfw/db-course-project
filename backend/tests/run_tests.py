"""Run from the repository root: python backend/tests/run_tests.py"""
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys


def main():
    if not __debug__:
        sys.exit("Run without -O so assertions are enabled.")
    root = Path(__file__).resolve().parents[2]
    project = "markettest" + secrets.token_hex(8)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = str(sock.getsockname()[1])
    env = dict(os.environ, WEB_PORT=port, MARKET_TEST_PORT=port,
               POSTGRES_PASSWORD=secrets.token_hex(24), APP_PASSWORD=secrets.token_hex(24),
               JWT_SECRET_KEY=secrets.token_hex(32))

    def compose(*args):
        subprocess.run(["docker", "compose", "-f", "compose.yaml", "-p", project, *args],
                       cwd=root, env=env, check=True)

    try:
        compose("up", "-d", "--build", "--wait", "--wait-timeout", "120")
        subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "backend/tests", "-v"],
                       cwd=root, env=env, check=True)
    finally:
        # Only the randomly named test project has these volumes.
        compose("down", "--volumes", "--rmi", "local")


if __name__ == "__main__":
    main()
