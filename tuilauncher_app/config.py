"""Game library configuration (JSON) + defaults for the demo prototype."""

from __future__ import annotations

import json
import os
from pathlib import Path

APP_DIR = ".config/rockettui"
DATA_DIR = ".local/share/rockettui"


def default_config() -> dict:
    return {
        "version": 1,
        "games": [
            {
                "id": "stardew-valley",
                "name": "Stardew Valley",
                "genre": "Sim / Fazenda",
                "source": "steam",
                "appid": "413150",
                "command": "",
                "art": "builtin:farm",
                "description": "Cultive, pesque e reconstrua a fazenda do avô no vale.",
                "favorite": True,
            },
            {
                "id": "hollow-knight",
                "name": "Hollow Knight",
                "genre": "Metroidvania",
                "source": "steam",
                "appid": "367520",
                "command": "",
                "art": "builtin:knight",
                "description": "Explore Hallownest, um reino subterrâneo de insetos e segredos.",
                "favorite": False,
            },
            {
                "id": "terraria",
                "name": "Terraria",
                "genre": "Sandbox / Aventura",
                "source": "steam",
                "appid": "105600",
                "command": "",
                "art": "builtin:terrain",
                "description": "Minere, construa e enfrente chefes em um mundo 2D infinito.",
                "favorite": False,
            },
            {
                "id": "celeste",
                "name": "Celeste",
                "genre": "Plataforma",
                "source": "steam",
                "appid": "504230",
                "command": "",
                "art": "builtin:mountain",
                "description": "Escale a montanha Celeste com controles precisos e muita determinação.",
                "favorite": False,
            },
            {
                "id": "vampire-survivors",
                "name": "Vampire Survivors",
                "genre": "Bullet Heaven",
                "source": "steam",
                "appid": "1794680",
                "command": "",
                "art": "builtin:survivors",
                "description": "Sobreviva a hordas enquanto suas armas evoluem sozinhas.",
                "favorite": False,
            },
            {
                "id": "balatro",
                "name": "Balatro",
                "genre": "Deckbuilding / Roguelike",
                "source": "steam",
                "appid": "2379780",
                "command": "",
                "art": "builtin:cards",
                "description": "Combine cartas de poker e multiplicadores para quebrar a banca.",
                "favorite": True,
            },
            {
                "id": "papers-please",
                "name": "Papers, Please",
                "genre": "Narrativa / Sim",
                "source": "steam",
                "appid": "239030",
                "command": "",
                "art": "builtin:booth",
                "description": "Inspecione documentos na fronteira e decida quem entra.",
                "favorite": False,
            },
            {
                "id": "custom-demo",
                "name": "Comando Customizado",
                "genre": "Exemplo / RetroArch",
                "source": "cmd",
                "appid": "",
                "command": 'echo "Aqui entra seu comando: retroarch -L core.so jogo.rom"',
                "art": "builtin:arcade",
                "description": "Exemplo de jogo lançado por comando arbitrário (editável com 'e').",
                "favorite": False,
            },
        ],
    }


def config_path(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    env = os.environ.get("ROCKETTUI_CONFIG") or os.environ.get("TUILAUNCHER_CONFIG")
    if env:
        return Path(env).expanduser().resolve()
    new = Path.home() / APP_DIR / "games.json"
    old = Path.home() / ".config/tuilauncher/games.json"
    if not new.exists() and old.exists():
        return old
    return new


def data_dir() -> Path:
    return Path.home() / DATA_DIR


def playtime_path() -> Path:
    return data_dir() / "playtime.json"


def load_config(path: Path) -> dict:
    if not path.exists():
        cfg = default_config()
        save_config(path, cfg)
        return cfg
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or not isinstance(data.get("games"), list):
        raise ValueError(f"configuração inválida em {path}")
    return data


def save_config(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)
