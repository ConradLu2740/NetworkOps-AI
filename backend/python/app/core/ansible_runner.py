"""
Ansible 自动化执行模块

封装 ansible-playbook CLI 调用，提供安全的 Playbook 执行能力，
支持白名单目录、超时控制和输出截断。
"""

import os
import asyncio
import time
import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field, asdict

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 120
MAX_OUTPUT_LENGTH = 50000
DEFAULT_PLAYBOOK_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "playbooks")


@dataclass
class PlaybookResult:
    """Playbook 执行结果"""
    playbook: str = ""
    status: str = "pending"
    return_code: int = -1
    stdout: str = ""
    stderr: str = ""
    started_at: str = ""
    finished_at: str = ""
    duration: float = 0.0
    hosts_reached: int = 0
    hosts_ok: int = 0
    hosts_failed: int = 0
    hosts_unreachable: int = 0


class AnsibleRunner:
    """
    Ansible Playbook 执行器
    
    封装 ansible-playbook 命令行调用，提供安全约束和结果解析。
    """
    
    def __init__(
        self,
        playbook_dir: str = None,
        timeout: int = DEFAULT_TIMEOUT,
        allowed_dirs: List[str] = None,
    ):
        """
        初始化 Ansible 执行器
        
        Args:
            playbook_dir: Playbook 文件目录
            timeout: 执行超时时间（秒）
            allowed_dirs: 允许执行的目录白名单
        """
        self.playbook_dir = playbook_dir or DEFAULT_PLAYBOOK_DIR
        self.timeout = timeout
        self.allowed_dirs = allowed_dirs or [self.playbook_dir]
        self._history: List[PlaybookResult] = []
    
    def _validate_playbook_path(self, playbook: str) -> Optional[str]:
        """
        验证 Playbook 路径安全性
        
        Args:
            playbook: Playbook 文件路径
            
        Returns:
            错误信息，如果验证通过则返回 None
        """
        if '..' in playbook:
            return "Playbook 路径不允许包含 .."
        
        if os.path.isabs(playbook):
            allowed = False
            for d in self.allowed_dirs:
                if playbook.startswith(os.path.abspath(d)):
                    allowed = True
                    break
            if not allowed:
                return f"Playbook 路径不在允许的目录内: {self.allowed_dirs}"
        else:
            full_path = os.path.join(self.playbook_dir, playbook)
            if not os.path.exists(full_path):
                return f"Playbook 文件不存在: {full_path}"
        
        return None
    
    async def run_playbook(
        self,
        playbook: str,
        inventory: str = "localhost,",
        extra_vars: Dict[str, Any] = None,
        limit: str = None,
        check_mode: bool = False,
    ) -> Dict[str, Any]:
        """
        执行 Ansible Playbook
        
        Args:
            playbook: Playbook 文件名或路径
            inventory: 库存文件或主机列表
            extra_vars: 额外变量
            limit: 限制执行的主机
            check_mode: 是否为检查模式（dry-run）
            
        Returns:
            执行结果字典
        """
        validation_error = self._validate_playbook_path(playbook)
        if validation_error:
            return {"status": "error", "message": validation_error}
        
        if not os.path.isabs(playbook):
            playbook = os.path.join(self.playbook_dir, playbook)
        
        cmd = ["ansible-playbook", playbook, "-i", inventory]
        
        if extra_vars:
            import json
            cmd.extend(["--extra-vars", json.dumps(extra_vars)])
        
        if limit:
            cmd.extend(["--limit", limit])
        
        if check_mode:
            cmd.append("--check")
        
        result = PlaybookResult(
            playbook=os.path.basename(playbook),
            status="running",
            started_at=time.strftime("%Y-%m-%dT%H:%M:%S"),
        )
        
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            
            try:
                stdout_bytes, stderr_bytes = await asyncio.wait_for(
                    process.communicate(), timeout=self.timeout
                )
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
                result.status = "timeout"
                result.stderr = f"执行超时（{self.timeout}秒）"
                self._history.append(result)
                return asdict(result)
            
            result.return_code = process.returncode
            result.stdout = stdout_bytes.decode('utf-8', errors='replace')[:MAX_OUTPUT_LENGTH]
            result.stderr = stderr_bytes.decode('utf-8', errors='replace')[:10000]
            result.finished_at = time.strftime("%Y-%m-%dT%H:%M:%S")
            result.duration = time.time() - time.mktime(time.strptime(result.started_at, "%Y-%m-%dT%H:%M:%S"))
            
            result.status = "success" if process.returncode == 0 else "failed"
            
            self._parse_playbook_output(result)
            
        except FileNotFoundError:
            result.status = "error"
            result.stderr = "ansible-playbook 命令未找到，请确认 Ansible 已安装"
        except Exception as e:
            result.status = "error"
            result.stderr = str(e)
        
        self._history.append(result)
        return asdict(result)
    
    def _parse_playbook_output(self, result: PlaybookResult) -> None:
        """解析 Playbook 输出，提取统计信息"""
        import re
        
        recap_pattern = re.compile(
            r'(\w+)\s*:\s*ok=(\d+)\s+changed=(\d+)\s+unreachable=(\d+)\s+failed=(\d+)'
        )
        
        for match in recap_pattern.finditer(result.stdout):
            result.hosts_reached += 1
            ok_count = int(match.group(2))
            failed_count = int(match.group(5))
            unreachable_count = int(match.group(4))
            
            result.hosts_ok += ok_count
            result.hosts_failed += failed_count
            result.hosts_unreachable += unreachable_count
    
    def list_playbooks(self) -> Dict[str, Any]:
        """
        列出可用的 Playbook 文件
        
        Returns:
            Playbook 文件列表
        """
        playbooks = []
        
        if os.path.exists(self.playbook_dir):
            for f in os.listdir(self.playbook_dir):
                if f.endswith(('.yml', '.yaml')):
                    filepath = os.path.join(self.playbook_dir, f)
                    playbooks.append({
                        "name": f,
                        "path": filepath,
                        "size": os.path.getsize(filepath),
                        "modified": os.path.getmtime(filepath),
                    })
        
        return {
            "status": "success",
            "playbook_dir": self.playbook_dir,
            "playbooks": playbooks,
            "count": len(playbooks),
        }
    
    def get_history(self, limit: int = 20) -> List[Dict[str, Any]]:
        """获取执行历史"""
        return [asdict(r) for r in self._history[-limit:]]
    
    def get_stats(self) -> Dict[str, Any]:
        """获取执行统计"""
        total = len(self._history)
        success = sum(1 for r in self._history if r.status == "success")
        failed = sum(1 for r in self._history if r.status == "failed")
        
        return {
            "total_executions": total,
            "success": success,
            "failed": failed,
            "timeout": sum(1 for r in self._history if r.status == "timeout"),
            "playbook_dir": self.playbook_dir,
        }


ansible_runner = AnsibleRunner()
