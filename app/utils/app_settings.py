from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


class AppSettingsStore:
    def __init__(self) -> None:
        self.config_dir = Path.home() / ".image2resize"
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.settings_file = self.config_dir / "settings.json"
        self.settings_path = str(self.settings_file)

        # 互換: 旧保存先
        self.legacy_files = [
            Path.home() / ".image2resize_settings.json",
        ]

    def save(self, data: Dict[str, Any]) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.settings_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.settings_file)

    def load(self) -> Dict[str, Any]:
        targets = [self.settings_file] + self.legacy_files
        for target in targets:
            if not target.exists():
                continue
            try:
                payload = json.loads(target.read_text(encoding="utf-8"))
                if isinstance(payload, dict):
                    if target != self.settings_file:
                        self.save(payload)
                    return payload
            except Exception:
                continue
        return {}
