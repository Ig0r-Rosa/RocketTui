"""Command resolution, game launching and local playtime tracking."""

from __future__ import annotations

import datetime as dt
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

from .config import data_dir, playtime_path


def launch_log_path(game: dict) -> Path:
    """Where stdout/stderr of detached games goes (never printed to the TUI)."""
    tag = str(game.get("id") or game.get("appid") or "game")
    tag = "".join(c if c.isalnum() or c in "-_" else "_" for c in tag)
    return data_dir() / "logs" / f"{tag}.log"


def screen_resolution() -> tuple[int, int]:
    """Best-effort current screen resolution for gamescope (TTY/X11/Wayland)."""
    # Framebuffer (TTY) - most reliable in console sessions.
    for fb in ("/sys/class/graphics/fb0/virtual_size",):
        try:
            raw = Path(fb).read_text().strip()
            if "," in raw:
                w, h = raw.split(",", 1)
                return int(w), int(h)
        except Exception:
            pass
    # DRM modes (TTY/KMS)
    try:
        for p in sorted(Path("/sys/class/drm").glob("card*-*/modes")):
            line = p.read_text().strip().splitlines()[0]
            if "x" in line:
                w, h = line.lower().split("x", 1)
                return int(w), int(h)
    except Exception:
        pass
    # xrandr (X11)
    try:
        out = subprocess.check_output(["xrandr"], text=True, stderr=subprocess.DEVNULL, timeout=1)
        for line in out.splitlines():
            if "*" in line:
                for tok in line.split():
                    if "x" in tok and tok[0].isdigit():
                        w, h = tok.split("x", 1)
                        return int(w), int(h.split("+")[0])
    except Exception:
        pass
    # fallback
    return 1920, 1080


def _apply_wrapper(wrapper: str, base_argv: list[str], shell: bool) -> tuple[list[str] | str, bool]:
    """Apply command wrapper. '%command%' is replaced by the base command."""
    base_str = base_argv if isinstance(base_argv, str) else shlex.join(base_argv)
    if "%command%" in wrapper:
        rendered = wrapper.replace("%command%", base_str)
        return rendered, True
    # no placeholder: treat wrapper as prefix tokens
    if shell:
        return f"{wrapper} {base_str}".strip(), True
    return shlex.split(wrapper) + (base_argv if isinstance(base_argv, list) else shlex.split(base_argv)), False


def build_command(game: dict) -> tuple[list[str] | str, bool]:
    """Return (argv or shell string, is_shell). Raises ValueError on bad config.

    Fields (independent):
      - appid: Steam AppID
      - path: executable/script path (non-steam)
      - command: wrapper/extra command (supports %command%) or standalone command
    """
    appid = str(game.get("appid") or "").strip()
    path = str(game.get("path") or "").strip()
    cmd = (game.get("command") or "").strip()
    shell = bool(game.get("shell"))

    # Base target
    if appid:
        if not appid.isdigit():
            raise ValueError("AppID Steam inválido")
        steam = shutil.which("steam")
        if steam:
            base = [steam, "-applaunch", appid]
        elif sys.platform == "darwin":
            base = ["open", f"steam://rungameid/{appid}"]
        else:
            opener = shutil.which("xdg-open") or shutil.which("gio")
            if not opener:
                raise ValueError("Steam não encontrado (instale steam ou xdg-open)")
            base = [opener, f"steam://rungameid/{appid}"]
    elif path:
        base = path if shell else shlex.split(path)
    elif cmd:
        # command-only (standalone)
        if shell:
            return cmd, True
        return shlex.split(cmd), False
    else:
        raise ValueError("informe AppID Steam, caminho ou comando")

    # Apply wrapper command (e.g. mangohud %command%, gamemoderun %command%)
    if cmd:
        if shell:
            return _apply_wrapper(cmd, base, shell=True)
        return _apply_wrapper(cmd, base, shell=False)

    return (base, shell) if isinstance(base, str) else (base, False)


def load_playtime() -> dict:
    path = playtime_path()
    if not path.exists():
        return {}
    try:
        with path.open(encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def save_playtime(data: dict) -> None:
    path = playtime_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def record_launch(game_id: str) -> None:
    """Update 'last' for fire-and-forget launches (playtime stays with Steam)."""
    data = load_playtime()
    entry = data.get(game_id, {"total": 0, "sessions": 0, "last": None})
    entry["last"] = dt.datetime.now().isoformat(timespec="minutes")
    data[game_id] = entry
    save_playtime(data)


def record_session(game_id: str, seconds: float) -> None:
    data = load_playtime()
    entry = data.get(game_id, {"total": 0, "sessions": 0, "last": None})
    entry["total"] = round(entry.get("total", 0) + max(0, seconds))
    entry["sessions"] = entry.get("sessions", 0) + 1
    entry["last"] = dt.datetime.now().isoformat(timespec="minutes")
    data[game_id] = entry
    save_playtime(data)


def is_detached(game: dict) -> bool:
    """Steam launches (and custom commands with 'detach': true) are fire-and-forget."""
    if bool(game.get("detach")):
        return True
    has_appid = bool(str(game.get("appid") or "").strip())
    has_path = bool(str(game.get("path") or "").strip())
    # Steam app launch (optionally with wrapper command) detaches by default.
    return has_appid and not has_path


def launch(game: dict) -> tuple[bool, str]:
    """Start the game. Steam detaches silently; foreground commands block until exit."""
    try:
        cmd, is_shell = build_command(game)
    except ValueError as e:
        return False, str(e)

    if is_detached(game):
        log = launch_log_path(game)
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            with log.open("ab") as out:
                subprocess.Popen(
                    cmd, shell=is_shell,
                    stdin=subprocess.DEVNULL, stdout=out,
                    stderr=subprocess.STDOUT,
                    start_new_session=True, close_fds=True,
                )
        except FileNotFoundError as e:
            return False, f"comando não encontrado: {e.filename}"
        except OSError as e:
            return False, str(e)
        if game.get("id"):
            record_launch(game["id"])
        return True, f"Iniciando {game.get('name', '')}..."

    # Foreground custom command (interactive terminal games, scripts, etc.)
    started = time.monotonic()
    try:
        subprocess.run(cmd, shell=is_shell, check=False)
        error, ok = "", True
    except KeyboardInterrupt:
        error, ok = "", True
    except FileNotFoundError as e:
        error, ok = f"comando não encontrado: {e.filename}", False
    except OSError as e:
        error, ok = str(e), False
    elapsed = time.monotonic() - started
    if ok and elapsed >= 2 and game.get("id"):
        record_session(game["id"], elapsed)
    printable = cmd if isinstance(cmd, str) else shlex.join(cmd)
    return ok, (error or f"sessão encerrada ({int(elapsed)}s) · {printable}")
