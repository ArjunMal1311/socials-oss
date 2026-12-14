"""The project's logger: one function, _log, used everywhere as `log(message, verbose, ...)`. Every message is
also appended to tmp/logs/<date>.log; what shows on screen depends on its level and on verbose.
"""
import os
import re
import json
import inspect

from datetime import datetime
from rich.markup import escape
from rich.console import Console
from typing import Optional, Dict, Any

console = Console()

def _log(message: str, verbose: bool = False, status=None, is_error: bool = False, is_warning: bool = False, api_info: Optional[Dict[str, Any]] = None, log_caller_file: Optional[str] = None, data: Optional[Dict[str, Any]] = None):
    """Log one message. It is always appended to tmp/logs/<date>.log. On screen: errors (red) and warnings
    (yellow) always print, with errors cut to a short line unless verbose; a plain message prints only if
    verbose, or updates the status spinner when one is passed. The calling file's name is added
    automatically.
    """
    if not log_caller_file:
        try:
            frame = inspect.currentframe()
            if frame and frame.f_back:
                log_caller_file = os.path.basename(frame.f_back.f_code.co_filename)
        except Exception:
            log_caller_file = "unknown"

    caller_info = f"[[dim][blue]{escape(log_caller_file)}[/blue][/dim]]" if log_caller_file else "[[dim][blue]unknown[/blue][/dim]]"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_prefix = f"{timestamp} | {caller_info} | "

    try:
        from socials.utils.paths import get_project_root
        project_root = get_project_root()
        log_dir = os.path.join(project_root, "tmp", "logs")
        os.makedirs(log_dir, exist_ok=True)
        
        log_file = os.path.join(log_dir, f"{datetime.now().strftime('%Y-%m-%d')}.log")
        
        clean_msg = re.sub(r'\[/?[^\]]+\]', '', message)
        log_line = f"{timestamp} | {log_caller_file} | {clean_msg}\n"
        
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(log_line)
    except Exception:
        pass

    if is_error:
        log_message = message
        if not verbose:
            match = re.search(r'(\d{3}\s+.*?)(?:\.|\n|$)', message)
            if match:
                log_message = f"Error: {match.group(1).strip()}"
            else:
                log_message = message.split('\\n')[0].strip()
        
        quota_str = ""
        if api_info and "error" not in api_info:
            rpm_current = api_info.get('rpm_current', 'N/A')
            rpm_limit = api_info.get('rpm_limit', 'N/A')
            rpd_current = api_info.get('rpd_current', 'N/A')
            rpd_limit = api_info.get('rpd_limit', -1)
            quota_str = (
                f" (RPM: {rpm_current}/{rpm_limit}, "
                f"RPD: {rpd_current}/{rpd_limit if rpd_limit != -1 else 'N/A'})")

        color = "bold red"
        console.print(f"{log_prefix}[{color}]{log_message}{quota_str}[/{color}]")

    elif is_warning:
        if status:
            status.update(f"{log_prefix}{message}")
        color = "yellow"
        console.print(f"{log_prefix}[{color}]{message}[/{color}]")

    elif status:
        if verbose:
            color = "white"
            console.print(f"{log_prefix}[{color}]{message}[/{color}]")
            if data:
                console.print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            status.update(f"{message}")

    elif verbose or os.getenv("SOCIALS_VERBOSE"):   # SOCIALS_VERBOSE=1 shows every message on screen
        color = "white"
        console.print(f"{log_prefix}[{color}]{message}[/{color}]")
        if data and verbose:
            console.print(json.dumps(data, indent=2, ensure_ascii=False))

