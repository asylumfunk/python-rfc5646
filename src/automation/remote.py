"""
Run remote Git and GitHub CLI commands with credential-safe diagnostics.
"""

import os
import re
import subprocess
import sys


def run_command(command: tuple[str, ...], *, display_output: bool = False) -> bytes:
    """
    Run a remote command and report its diagnostics without job credentials.

    Args:
        command: Executable and arguments in order. Supply credentials through
            the environment or a credential helper.
        display_output: Forward successful output after redacting credentials.

    Returns:
        Unmodified standard output on success.

    Raises:
        subprocess.CalledProcessError: The command failed. Captured output
            has GitHub tokens and HTTP URL credentials redacted.
    """
    result = subprocess.run(command, capture_output=True, check=False)
    if result.stderr:
        result.stderr = _redact_credentials(result.stderr)
        sys.stderr.write(result.stderr.decode(errors='replace'))
    if result.returncode and result.stdout:
        result.stdout = _redact_credentials(result.stdout)
    result.check_returncode()
    if display_output and result.stdout:
        sys.stdout.write(_redact_credentials(result.stdout).decode(errors='replace'))
    return result.stdout


def _redact_credentials(diagnostic: bytes) -> bytes:
    """
    Remove GitHub tokens and HTTP URL credentials from command diagnostics.

    Args:
        diagnostic: Output from a remote operation.

    Returns:
        Diagnostic bytes with credential values replaced.
    """
    diagnostic = re.sub(
        rb'(https?://)[^/\s]+@', rb'\1[redacted]@', diagnostic, flags=re.I
    )
    for name in ('GH_TOKEN', 'GITHUB_TOKEN'):
        token = os.environ.get(name)
        if token:
            diagnostic = diagnostic.replace(token.encode(), b'[redacted]')
    return diagnostic
