"""
Ansible Runner 单元测试

测试 Playbook 路径验证、列表查询、统计功能。
"""

import os
import pytest
from app.core.ansible_runner import AnsibleRunner, PlaybookResult


class TestAnsibleRunner:
    """Ansible Runner 功能测试"""

    def test_init_defaults(self):
        runner = AnsibleRunner()
        assert runner.timeout == 120
        assert runner.playbook_dir is not None

    def test_init_custom(self):
        runner = AnsibleRunner(playbook_dir="/tmp/playbooks", timeout=60)
        assert runner.timeout == 60
        assert runner.playbook_dir == "/tmp/playbooks"

    def test_validate_path_traversal(self):
        runner = AnsibleRunner()
        error = runner._validate_playbook_path("../../etc/passwd")
        assert error is not None
        assert ".." in error

    def test_validate_path_absolute_not_allowed(self):
        runner = AnsibleRunner(allowed_dirs=["/opt/playbooks"])
        error = runner._validate_playbook_path("C:\\Windows\\system32\\config")
        assert error is not None

    def test_validate_path_not_found(self):
        runner = AnsibleRunner()
        error = runner._validate_playbook_path("nonexistent.yml")
        assert error is not None
        assert "不存在" in error

    def test_list_playbooks_empty(self):
        runner = AnsibleRunner(playbook_dir="/tmp/nonexistent_dir_test")
        result = runner.list_playbooks()
        assert result["status"] == "success"
        assert result["count"] == 0

    def test_list_playbooks_with_files(self, tmp_path):
        pb_dir = str(tmp_path / "playbooks")
        os.makedirs(pb_dir)
        with open(os.path.join(pb_dir, "test.yml"), "w") as f:
            f.write("---\n- hosts: all\n  tasks: []\n")
        with open(os.path.join(pb_dir, "deploy.yaml"), "w") as f:
            f.write("---\n- hosts: all\n  tasks: []\n")
        with open(os.path.join(pb_dir, "readme.txt"), "w") as f:
            f.write("not a playbook")

        runner = AnsibleRunner(playbook_dir=pb_dir)
        result = runner.list_playbooks()
        assert result["count"] == 2

    def test_get_history_empty(self):
        runner = AnsibleRunner()
        assert runner.get_history() == []

    def test_get_stats(self):
        runner = AnsibleRunner()
        stats = runner.get_stats()
        assert stats["total_executions"] == 0
        assert stats["success"] == 0
        assert stats["failed"] == 0

    def test_playbook_result_defaults(self):
        r = PlaybookResult()
        assert r.status == "pending"
        assert r.return_code == -1
        assert r.hosts_reached == 0

    @pytest.mark.asyncio
    async def test_run_playbook_security_reject(self):
        runner = AnsibleRunner()
        result = await runner.run_playbook("../../etc/passwd")
        assert result["status"] == "error"
        assert ".." in result["message"]

    @pytest.mark.asyncio
    async def test_run_playbook_not_found(self):
        runner = AnsibleRunner()
        result = await runner.run_playbook("nonexistent.yml")
        assert result["status"] == "error"
        assert "不存在" in result["message"]

    @pytest.mark.asyncio
    async def test_run_playbook_cmd_not_found(self, tmp_path):
        pb_dir = str(tmp_path / "playbooks")
        os.makedirs(pb_dir)
        with open(os.path.join(pb_dir, "test.yml"), "w") as f:
            f.write("---\n- hosts: all\n  tasks: []\n")
        runner = AnsibleRunner(playbook_dir=pb_dir)
        result = await runner.run_playbook("test.yml")
        assert result["status"] == "error"
