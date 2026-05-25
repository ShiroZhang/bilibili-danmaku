"""配置模块测试"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.utils.config import Config


class TestConfig(unittest.TestCase):
    """测试配置加载"""

    def test_default_config(self) -> None:
        """测试默认配置"""
        config = Config()
        self.assertEqual(config.room_id, 0)
        self.assertEqual(config.uid, 0)
        self.assertEqual(config.reconnect.max_retries, 10)
        self.assertEqual(config.heartbeat.interval, 30.0)

    def test_from_env(self) -> None:
        """测试从环境变量创建"""
        config = Config.from_env(room_id=123456)
        self.assertEqual(config.room_id, 123456)

    def test_load_yaml(self) -> None:
        """测试从YAML加载"""
        yaml_content = """
room_id: 999999
uid: 12345
reconnect:
  max_retries: 5
heartbeat:
  interval: 15
display:
  show_enter: true
analysis:
  enabled: false
"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write(yaml_content)
            f.flush()
            config = Config.load(f.name)

        self.assertEqual(config.room_id, 999999)
        self.assertEqual(config.uid, 12345)
        self.assertEqual(config.reconnect.max_retries, 5)
        self.assertEqual(config.heartbeat.interval, 15)
        self.assertTrue(config.display.show_enter)
        self.assertFalse(config.analysis.enabled)

    def test_validate(self) -> None:
        """测试配置校验"""
        config = Config()
        errors = config.validate()
        self.assertTrue(any("room_id" in e for e in errors))

        config.room_id = 123456
        errors = config.validate()
        self.assertEqual(len(errors), 0)

    def test_load_missing_file(self) -> None:
        """测试加载不存在的文件"""
        with self.assertRaises(FileNotFoundError):
            Config.load("/nonexistent/config.yaml")


if __name__ == "__main__":
    unittest.main()
