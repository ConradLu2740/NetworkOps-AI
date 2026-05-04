"""
Agent工具层模块
定义AI可调用的工具函数，支持LLM通过Function Calling主动诊断网络问题

工具白名单：
- query_logs: 查询Go采集器的日志
- get_device_config: 查询知识库中的设备配置
- get_network_topology: 查询网络拓扑信息
"""

import os
import sys
import re
import json
import time
import asyncio
import ipaddress
import logging
import httpx
from typing import Dict, Any, List, Optional
from collections import defaultdict

logger = logging.getLogger("networkops.tools")

GO_SERVICE_URL = os.getenv("GO_SERVICE_URL", "http://localhost:8080")
KNOWLEDGE_BASE_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "..", "..", "knowledge_base"
)


class _ToolCache:
    """工具结果 TTL 缓存，避免短时间内重复查询相同目标"""

    MAX_ENTRIES = 200

    def __init__(self, ttl_seconds: int = 60):
        self._ttl = ttl_seconds
        self._store: Dict[str, tuple] = {}

    def _make_key(self, tool_name: str, arguments: Dict[str, Any]) -> str:
        return f"{tool_name}:{json.dumps(arguments, sort_keys=True)}"

    def get(self, tool_name: str, arguments: Dict[str, Any]) -> Optional[Any]:
        key = self._make_key(tool_name, arguments)
        if key in self._store:
            result, ts = self._store[key]
            if time.time() - ts < self._ttl:
                logger.info(f"工具缓存命中: {tool_name}")
                return result
            del self._store[key]
        return None

    def set(self, tool_name: str, arguments: Dict[str, Any], result: Any):
        key = self._make_key(tool_name, arguments)
        if len(self._store) >= self.MAX_ENTRIES:
            oldest_key = min(self._store, key=lambda k: self._store[k][1])
            del self._store[oldest_key]
        self._store[key] = (result, time.time())

    def clear(self):
        self._store.clear()


_tool_cache = _ToolCache(ttl_seconds=int(os.getenv("TOOL_CACHE_TTL_SECONDS", "60")))

_tool_rate_limit: Dict[str, List[float]] = defaultdict(list)
TOOL_RATE_LIMITS = {
    "ping_device": 10,
    "traceroute_device": 5,
    "snmp_query": 15,
    "discover_topology": 20,
    "create_ticket": 10,
    "query_ticket": 20,
    "run_ansible_playbook": 5,
}

OID_MAP = {
    "ifoperstatus": "1.3.6.1.2.1.2.2.1.8",
    "ifinoctets": "1.3.6.1.2.1.2.2.1.10",
    "ifoutoctets": "1.3.6.1.2.1.2.2.1.16",
    "sysdescr": "1.3.6.1.2.1.1.1.0",
    "sysuptime": "1.3.6.1.2.1.1.3.0",
    "sysname": "1.3.6.1.2.1.1.5.0",
}


def _validate_target(target: str) -> Optional[str]:
    """
    校验网络目标地址格式，防止SSRF攻击
    
    Args:
        target: 目标IP或域名
        
    Returns:
        错误信息，None表示校验通过
    """
    if not target or not target.strip():
        return "目标地址不能为空"
    
    target = target.strip()
    
    try:
        ip = ipaddress.ip_address(target)
        if ip.is_private:
            return f"禁止访问内网地址: {target}"
        if ip.is_loopback:
            return f"禁止访问回环地址: {target}"
        if ip.is_reserved:
            return f"禁止访问保留地址: {target}"
    except ValueError:
        if not re.match(r'^[a-zA-Z0-9][a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', target):
            return f"无效的目标地址格式: {target}"
    
    return None


def _check_rate_limit(tool_name: str) -> bool:
    """
    检查工具调用速率是否超限
    
    Args:
        tool_name: 工具名称
        
    Returns:
        True表示允许调用，False表示超限
    """
    now = time.time()
    window = _tool_rate_limit[tool_name]
    window[:] = [t for t in window if now - t < 60]
    limit = TOOL_RATE_LIMITS.get(tool_name, 30)
    if len(window) >= limit:
        return False
    window.append(now)
    return True


def get_tools_definition() -> List[Dict[str, Any]]:
    """
    获取所有可用工具的OpenAI Function Calling格式定义
    
    Returns:
        工具定义列表，符合OpenAI Function Calling规范
    """
    return [
        {
            "type": "function",
            "function": {
                "name": "query_logs",
                "description": "查询Go采集器采集的网络设备日志。可用于排查故障、分析异常。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "limit": {
                            "type": "integer",
                            "description": "返回的日志条数，默认20，最大100",
                            "default": 20
                        },
                        "level": {
                            "type": "string",
                            "description": "日志级别过滤，如 ERROR、WARNING、INFO",
                            "enum": ["ERROR", "WARNING", "INFO", "CRITICAL", "EMERGENCY"]
                        },
                        "keyword": {
                            "type": "string",
                            "description": "关键词过滤，在日志内容中搜索"
                        }
                    },
                    "required": []
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_device_config",
                "description": "从知识库中查询指定设备的配置信息。可用于查看设备当前配置、排查配置问题。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "device_name": {
                            "type": "string",
                            "description": "设备名称或IP，如 Core-SW1、192.168.1.1"
                        },
                        "config_type": {
                            "type": "string",
                            "description": "配置类型，如 interface、vlan、ospf、bgp",
                            "enum": ["interface", "vlan", "ospf", "bgp", "acl", "route", "all"]
                        }
                    },
                    "required": ["device_name"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_network_topology",
                "description": "查询网络拓扑信息，了解设备之间的连接关系。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "device_name": {
                            "type": "string",
                            "description": "可选，指定设备名称获取其邻居设备。为空则返回整体拓扑概览。"
                        }
                    },
                    "required": []
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "ping_device",
                "description": "通过ping命令检测目标设备的网络连通性，返回丢包率和延迟统计",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "target": {
                            "type": "string",
                            "description": "目标设备IP地址或主机名"
                        },
                        "count": {
                            "type": "integer",
                            "description": "ping次数，默认4，范围1-10",
                            "default": 4
                        }
                    },
                    "required": ["target"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "traceroute_device",
                "description": "追踪到目标设备的路由路径，显示每一跳的IP地址和延迟",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "target": {
                            "type": "string",
                            "description": "目标设备IP地址或主机名"
                        },
                        "max_hops": {
                            "type": "integer",
                            "description": "最大跳数，默认30，范围1-30",
                            "default": 30
                        }
                    },
                    "required": ["target"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "snmp_query",
                "description": "通过SNMP协议查询网络设备MIB信息，支持查询接口状态、CPU/内存使用率、光功率等",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "target": {
                            "type": "string",
                            "description": "目标设备IP地址"
                        },
                        "oid": {
                            "type": "string",
                            "description": "SNMP OID或预定义名称。预定义: ifOperStatus(接口状态), ifInOctets(入流量), ifOutOctets(出流量), sysDescr(系统描述), sysUpTime(运行时间), sysName(设备名)"
                        },
                        "community": {
                            "type": "string",
                            "description": "SNMP Community字符串，默认public",
                            "default": "public"
                        },
                        "port": {
                            "type": "integer",
                            "description": "SNMP端口，默认161",
                            "default": 161
                        }
                    },
                    "required": ["target", "oid"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "discover_topology",
                "description": "查询LLDP/CDP自动发现的网络拓扑邻居关系，了解设备间的物理连接",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "device_name": {
                            "type": "string",
                            "description": "可选，指定设备名获取其邻居。为空则返回所有发现的邻居"
                        }
                    },
                    "required": []
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "create_ticket",
                "description": "在ITSM系统中创建故障工单，用于故障上报和跟踪处理",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "title": {
                            "type": "string",
                            "description": "工单标题"
                        },
                        "description": {
                            "type": "string",
                            "description": "工单详细描述"
                        },
                        "priority": {
                            "type": "string",
                            "description": "优先级: P0(紧急)、P1(高)、P2(中)、P3(低)",
                            "enum": ["P0", "P1", "P2", "P3"],
                            "default": "P2"
                        },
                        "category": {
                            "type": "string",
                            "description": "故障类别",
                            "enum": ["network_fault", "performance", "security", "configuration", "capacity", "maintenance", "other"],
                            "default": "other"
                        },
                        "device_name": {
                            "type": "string",
                            "description": "关联的设备名称"
                        }
                    },
                    "required": ["title"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "query_ticket",
                "description": "查询ITSM工单状态和详情",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "ticket_id": {
                            "type": "string",
                            "description": "工单ID，如 TK-A1B2C3D4"
                        }
                    },
                    "required": ["ticket_id"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "run_ansible_playbook",
                "description": "执行Ansible Playbook自动化运维任务，支持网络设备配置备份、批量配置下发等",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "playbook": {
                            "type": "string",
                            "description": "Playbook文件名"
                        },
                        "inventory": {
                            "type": "string",
                            "description": "目标主机或库存文件，默认localhost",
                            "default": "localhost,"
                        },
                        "extra_vars": {
                            "type": "object",
                            "description": "额外变量，键值对格式"
                        },
                        "check_mode": {
                            "type": "boolean",
                            "description": "是否为检查模式（dry-run），默认false",
                            "default": False
                        }
                    },
                    "required": ["playbook"]
                }
            }
        }
    ]


async def _snmp_query(target: str, oid: str, community: str = "public", port: int = 161) -> Dict[str, Any]:
    """
    通过SNMP协议查询网络设备MIB信息
    
    Args:
        target: 目标设备IP地址
        oid: SNMP OID或预定义名称
        community: SNMP Community字符串
        port: SNMP端口
        
    Returns:
        SNMP查询结果
    """
    validation_error = _validate_target(target)
    if validation_error:
        return {"status": "error", "message": validation_error}

    resolved_oid = OID_MAP.get(oid.lower().strip(), oid)

    try:
        from pysnmp.hlapi.v3arch.asyncio import (
            get_cmd, SnmpEngine, CommunityData, UdpTransportTarget,
            ContextData, ObjectType, ObjectIdentity
        )

        iterator = get_cmd(
            SnmpEngine(),
            CommunityData(community),
            await UdpTransportTarget.create((target, port), timeout=5, retries=2),
            ContextData(),
            ObjectType(ObjectIdentity(resolved_oid))
        )

        errorIndication, errorStatus, errorIndex, varBinds = await iterator

        if errorIndication:
            return {"status": "error", "message": str(errorIndication), "target": target}

        if errorStatus:
            return {
                "status": "error",
                "message": f"SNMP错误: {errorStatus.prettyPrint()} at {errorIndex}",
                "target": target
            }

        results = []
        for varBind in varBinds:
            oid_str = str(varBind[0])
            value = varBind[1]
            results.append({
                "oid": oid_str,
                "value": str(value),
                "type": type(value).__name__
            })

        return {
            "status": "success",
            "target": target,
            "query_oid": resolved_oid,
            "original_oid": oid,
            "results": results
        }
    except ImportError:
        return {
            "status": "error",
            "message": "pysnmp未安装，请运行: pip install pysnmp-lextudio"
        }
    except Exception as e:
        return {"status": "error", "message": f"SNMP查询失败: {str(e)}", "target": target}


async def _discover_topology(device_name: str = None) -> Dict[str, Any]:
    """
    查询 LLDP/CDP 自动发现的网络拓扑邻居关系
    
    Args:
        device_name: 可选，指定设备名获取其邻居
        
    Returns:
        拓扑邻居列表
    """
    from app.core.topology_discovery import topology_db
    neighbors = topology_db.get_neighbors(device_name)
    return {
        "status": "success",
        "neighbors": neighbors,
        "count": len(neighbors),
    }


async def _create_ticket(title: str, description: str = "", priority: str = "P2",
                         category: str = "other", device_name: str = "") -> Dict[str, Any]:
    """
    在 ITSM 系统中创建故障工单
    
    Args:
        title: 工单标题
        description: 工单描述
        priority: 优先级 P0-P3
        category: 故障类别
        device_name: 关联设备
        
    Returns:
        创建结果
    """
    from app.core.itsm import itsm_system
    return itsm_system.create_ticket(
        title=title, description=description, priority=priority,
        category=category, device_name=device_name,
    )


async def _query_ticket(ticket_id: str) -> Dict[str, Any]:
    """
    查询 ITSM 工单状态和详情
    
    Args:
        ticket_id: 工单ID
        
    Returns:
        工单详情
    """
    from app.core.itsm import itsm_system
    return itsm_system.query_ticket(ticket_id)


async def _run_ansible_playbook(playbook: str, inventory: str = "localhost,",
                                extra_vars: Dict = None, check_mode: bool = False) -> Dict[str, Any]:
    """
    执行 Ansible Playbook 自动化运维任务
    
    Args:
        playbook: Playbook 文件名
        inventory: 目标主机或库存文件
        extra_vars: 额外变量
        check_mode: 是否为检查模式
        
    Returns:
        执行结果
    """
    from app.core.ansible_runner import ansible_runner
    return await ansible_runner.run_playbook(
        playbook=playbook, inventory=inventory,
        extra_vars=extra_vars, check_mode=check_mode,
    )


async def execute_tool(tool_name: str, arguments: Dict[str, Any]) -> str:
    """
    执行指定的工具函数，支持TTL缓存
    
    Args:
        tool_name: 工具名称
        arguments: 工具参数
        
    Returns:
        工具执行结果的JSON字符串
    """
    cached = _tool_cache.get(tool_name, arguments)
    if cached is not None:
        return cached

    tools_map = {
        "query_logs": _query_logs,
        "get_device_config": _get_device_config,
        "get_network_topology": _get_network_topology,
        "ping_device": _ping_device,
        "traceroute_device": _traceroute_device,
        "snmp_query": _snmp_query,
        "discover_topology": _discover_topology,
        "create_ticket": _create_ticket,
        "query_ticket": _query_ticket,
        "run_ansible_playbook": _run_ansible_playbook,
    }
    
    if tool_name not in tools_map:
        return json.dumps({"error": f"未知工具: {tool_name}"})
    
    try:
        result = await tools_map[tool_name](**arguments)
        result_str = json.dumps(result, ensure_ascii=False)
        if "error" not in result:
            _tool_cache.set(tool_name, arguments, result_str)
        return result_str
    except Exception as e:
        logger.error(f"工具 {tool_name} 执行失败: {e}")
        return json.dumps({"error": f"工具执行失败: {str(e)}"})


async def _query_logs(limit: int = 20, level: str = None, keyword: str = None) -> Dict[str, Any]:
    """
    查询Go采集器采集的网络设备日志
    
    Args:
        limit: 返回的日志条数
        level: 日志级别过滤
        keyword: 关键词过滤
        
    Returns:
        日志查询结果
    """
    params = {"limit": min(limit, 100)}
    if level:
        params["level"] = level
    
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(f"{GO_SERVICE_URL}/api/v1/logs", params=params)
            resp.raise_for_status()
            data = resp.json()
        
        logs = data.get("logs", [])
        
        if keyword:
            logs = [log for log in logs if keyword.lower() in log.get("message", "").lower()]
        
        return {
            "status": "success",
            "logs": logs[:limit],
            "count": len(logs[:limit]),
            "query_params": {"limit": limit, "level": level, "keyword": keyword}
        }
    except httpx.ConnectError:
        return {
            "status": "error",
            "message": "无法连接到Go日志采集服务，请检查服务是否运行",
            "logs": []
        }
    except Exception as e:
        return {"status": "error", "message": str(e), "logs": []}


async def _get_device_config(device_name: str, config_type: str = "all") -> Dict[str, Any]:
    """
    从知识库中查询指定设备的配置信息
    
    Args:
        device_name: 设备名称或IP
        config_type: 配置类型
        
    Returns:
        设备配置信息
    """
    knowledge_base = os.path.abspath(KNOWLEDGE_BASE_DIR)
    
    if not os.path.exists(knowledge_base):
        return {"status": "error", "message": "知识库目录不存在", "configs": []}
    
    configs = []
    device_name_lower = device_name.lower()
    
    for filename in os.listdir(knowledge_base):
        if not filename.endswith(('.txt', '.md')):
            continue
        
        filepath = os.path.join(knowledge_base, filename)
        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
        except Exception:
            continue
        
        if device_name_lower in content.lower() or device_name_lower in filename.lower():
            if config_type == "all":
                configs.append({
                    "filename": filename,
                    "content": content[:2000],
                    "source": "knowledge_base"
                })
            else:
                lines = content.split('\n')
                relevant_lines = []
                capture = False
                
                for line in lines:
                    if config_type.lower() in line.lower():
                        capture = True
                    if capture:
                        relevant_lines.append(line)
                        if len(relevant_lines) > 50:
                            break
                
                if relevant_lines:
                    configs.append({
                        "filename": filename,
                        "content": '\n'.join(relevant_lines),
                        "config_type": config_type,
                        "source": "knowledge_base"
                    })
    
    return {
        "status": "success",
        "device_name": device_name,
        "configs": configs[:5],
        "count": len(configs[:5])
    }


async def _get_network_topology(device_name: str = None) -> Dict[str, Any]:
    """
    查询网络拓扑信息，返回文本描述和结构化JSON数据
    
    Args:
        device_name: 可选，指定设备名称获取其邻居设备
        
    Returns:
        网络拓扑信息，包含文本描述和可视化用的nodes/links数据
    """
    knowledge_base = os.path.abspath(KNOWLEDGE_BASE_DIR)
    topology_file = os.path.join(knowledge_base, "network_topology.txt")
    
    if not os.path.exists(topology_file):
        return {
            "status": "warning",
            "message": "网络拓扑文件不存在（knowledge_base/network_topology.txt）",
            "topology": {}
        }
    
    try:
        with open(topology_file, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
    except Exception as e:
        return {"status": "error", "message": str(e), "topology": {}}
    
    graph_data = _parse_topology_to_graph(content)
    
    if device_name:
        device_lower = device_name.lower()
        lines = content.split('\n')
        relevant_sections = []
        capture = False
        
        for line in lines:
            if device_lower in line.lower():
                capture = True
            if capture:
                relevant_sections.append(line)
                if len(relevant_sections) > 30:
                    break
        
        return {
            "status": "success",
            "device_name": device_name,
            "topology_info": '\n'.join(relevant_sections) if relevant_sections else f"未找到设备 {device_name} 的拓扑信息",
            "graph": graph_data,
            "source": "knowledge_base"
        }
    else:
        return {
            "status": "success",
            "topology_info": content[:3000],
            "graph": graph_data,
            "source": "knowledge_base",
            "message": "返回网络拓扑概览（完整信息请指定设备名称）"
        }


def _parse_topology_to_graph(content: str) -> Dict[str, Any]:
    """
    解析拓扑文本文件，提取设备节点和连接关系为可视化JSON格式

    解析策略：
    1. 提取具名设备（主机名+IP），如 Core-SW-BJ-01(10.0.0.1)
    2. 提取网络分区（VLAN/子网），如 办公区、服务器区
    3. 根据拓扑层级和连接描述建立 links
    4. 过滤掉非设备文本行

    Args:
        content: 拓扑文件原始文本

    Returns:
        {"nodes": [...], "links": [...]} 格式的图数据
    """
    nodes: Dict[str, Dict] = {}
    links: List[Dict] = []

    type_keywords = {
        "router": ["router", "rt-", "路由", "出口"],
        "switch": ["switch", "sw-", "交换机", "核心层", "汇聚层", "接入层"],
        "firewall": ["firewall", "fw-", "防火墙", "asa"],
        "server": ["server", "服务器", "网关", "wlc", "ac"],
    }

    def detect_type(name: str) -> str:
        name_lower = name.lower()
        for dtype, keywords in type_keywords.items():
            for kw in keywords:
                if kw in name_lower:
                    return dtype
        return "unknown"

    device_pattern = re.compile(
        r'([A-Z][A-Za-z0-9\-]+(?:RT|SW|FW|SRV|ASA|WLC)[\w\-]*)'
        r'(?:\s*[（(]\s*(\d{1,3}(?:\.\d{1,3}){3})\s*[）)])?'
    )
    ip_in_parens = re.compile(
        r'([A-Z][A-Za-z0-9\-]+(?:RT|SW|FW|SRV|ASA|WLC)[\w\-]*)'
        r'\s*[（(]\s*(\d{1,3}(?:\.\d{1,3}){3})\s*[）)]'
    )
    zone_pattern = re.compile(
        r'(\d+\.\s*(?:办公区|服务器区|DMZ区|管理区|无线网络|核心层|汇聚层|接入层))'
    )

    core_devices = []
    dist_devices = []
    access_devices = []
    edge_devices = []
    zone_nodes = []

    for line in content.split('\n'):
        line = line.strip()
        if not line or line.startswith('#'):
            continue

        for match in device_pattern.finditer(line):
            dev_name = match.group(1)
            dev_ip = match.group(2) if match.lastindex and match.lastindex >= 2 else None
            if dev_name not in nodes:
                node = {
                    "id": dev_name,
                    "name": dev_name,
                    "type": detect_type(dev_name),
                }
                if dev_ip:
                    node["ip"] = dev_ip
                nodes[dev_name] = node

                name_lower = dev_name.lower()
                if 'core' in name_lower or 'core-sw' in name_lower:
                    core_devices.append(dev_name)
                elif 'dist' in name_lower:
                    dist_devices.append(dev_name)
                elif 'acc' in name_lower:
                    access_devices.append(dev_name)
                elif 'edge' in name_lower or 'rt-' in name_lower:
                    edge_devices.append(dev_name)

        for match in zone_pattern.finditer(line):
            zone_name = match.group(1)
            if zone_name not in nodes:
                nodes[zone_name] = {
                    "id": zone_name,
                    "name": zone_name,
                    "type": "zone",
                }
                zone_nodes.append(zone_name)

    if not nodes:
        return {"nodes": [], "links": []}

    for i in range(len(core_devices)):
        for j in range(i + 1, len(core_devices)):
            links.append({"source": core_devices[i], "target": core_devices[j]})

    for dist in dist_devices:
        name_lower = dist.lower()
        if '01' in name_lower or '03' in name_lower:
            target = core_devices[0] if core_devices else None
        else:
            target = core_devices[1] if len(core_devices) > 1 else (core_devices[0] if core_devices else None)
        if target:
            links.append({"source": dist, "target": target})

    for acc in access_devices:
        if dist_devices:
            target = dist_devices[hash(acc) % len(dist_devices)]
            links.append({"source": acc, "target": target})

    for edge in edge_devices:
        for core in core_devices:
            links.append({"source": edge, "target": core})

    for zone in zone_nodes:
        if core_devices:
            links.append({"source": zone, "target": core_devices[0]})

    return {
        "nodes": list(nodes.values()),
        "links": links,
    }


async def _ping_device(target: str, count: int = 4) -> Dict[str, Any]:
    """
    通过ping命令检测目标设备的网络连通性

    Args:
        target: 目标设备IP地址或主机名
        count: ping次数，范围1-10

    Returns:
        包含丢包率和延迟统计的结果字典
    """
    validation_error = _validate_target(target)
    if validation_error:
        return {"error": validation_error}

    if not (1 <= count <= 10):
        return {"error": "count 必须在 1-10 之间"}

    if not _check_rate_limit("ping_device"):
        return {"error": "ping_device 调用频率超限，请稍后再试"}

    if sys.platform == "win32":
        cmd = ["ping", "-n", str(count), "-w", "3000", target]
    else:
        cmd = ["ping", "-c", str(count), "-W", "3", target]

    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=10)
        output = stdout.decode("utf-8", errors="ignore")
    except asyncio.TimeoutError:
        return {"error": "ping 命令执行超时（10秒）", "target": target}
    except Exception as e:
        return {"error": f"ping 命令执行失败: {str(e)}", "target": target}

    return _parse_ping_output(output, target, count)


def _parse_ping_output(output: str, target: str, count: int) -> Dict[str, Any]:
    """
    解析ping命令输出，提取丢包率和延迟统计

    Args:
        output: ping命令的原始输出
        target: 目标地址
        count: 发送的包数

    Returns:
        解析结果字典
    """
    import re

    result = {
        "status": "success",
        "target": target,
        "packets_sent": count,
        "packets_received": 0,
        "packet_loss_percent": 100.0,
        "avg_latency_ms": None,
        "min_latency_ms": None,
        "max_latency_ms": None,
    }

    if sys.platform == "win32":
        loss_match = re.search(r"丢失\s*=\s*(\d+)", output)
        if not loss_match:
            loss_match = re.search(r"Lost\s*=\s*(\d+)", output)
        if loss_match:
            lost = int(loss_match.group(1))
            result["packets_received"] = count - lost
            result["packet_loss_percent"] = round(lost / count * 100, 1)

        avg_match = re.search(r"平均\s*=\s*(\d+)\s*ms", output)
        if not avg_match:
            avg_match = re.search(r"Average\s*=\s*(\d+)\s*ms", output)
        if avg_match:
            result["avg_latency_ms"] = float(avg_match.group(1))

        min_match = re.search(r"最短\s*=\s*(\d+)\s*ms", output)
        if not min_match:
            min_match = re.search(r"Minimum\s*=\s*(\d+)\s*ms", output)
        if min_match:
            result["min_latency_ms"] = float(min_match.group(1))

        max_match = re.search(r"最长\s*=\s*(\d+)\s*ms", output)
        if not max_match:
            max_match = re.search(r"Maximum\s*=\s*(\d+)\s*ms", output)
        if max_match:
            result["max_latency_ms"] = float(max_match.group(1))
    else:
        loss_match = re.search(r"(\d+(?:\.\d+)?)%\s+packet loss", output)
        if loss_match:
            result["packet_loss_percent"] = float(loss_match.group(1))
            result["packets_received"] = round(count * (1 - float(loss_match.group(1)) / 100))

        rtt_match = re.search(
            r"rtt min/avg/max/mdev\s*=\s*([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+)\s*ms",
            output,
        )
        if rtt_match:
            result["min_latency_ms"] = float(rtt_match.group(1))
            result["avg_latency_ms"] = float(rtt_match.group(2))
            result["max_latency_ms"] = float(rtt_match.group(3))

    return result


async def _traceroute_device(target: str, max_hops: int = 30) -> Dict[str, Any]:
    """
    追踪到目标设备的路由路径

    Args:
        target: 目标设备IP地址或主机名
        max_hops: 最大跳数，范围1-30

    Returns:
        包含路由路径跳数信息的结果字典
    """
    validation_error = _validate_target(target)
    if validation_error:
        return {"error": validation_error}

    if not (1 <= max_hops <= 30):
        return {"error": "max_hops 必须在 1-30 之间"}

    if not _check_rate_limit("traceroute_device"):
        return {"error": "traceroute_device 调用频率超限，请稍后再试"}

    if sys.platform == "win32":
        cmd = ["tracert", "-d", "-h", str(max_hops), "-w", "3000", target]
    else:
        cmd = ["traceroute", "-n", "-m", str(max_hops), "-w", "3", target]

    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30)
        output = stdout.decode("utf-8", errors="ignore")
    except asyncio.TimeoutError:
        return {"error": "traceroute 命令执行超时（30秒）", "target": target}
    except Exception as e:
        return {"error": f"traceroute 命令执行失败: {str(e)}", "target": target}

    return _parse_traceroute_output(output, target)


def _parse_traceroute_output(output: str, target: str) -> Dict[str, Any]:
    """
    解析traceroute命令输出，提取每一跳信息

    Args:
        output: traceroute命令的原始输出
        target: 目标地址

    Returns:
        解析结果字典
    """
    import re

    hops = []

    if sys.platform == "win32":
        for line in output.splitlines():
            match = re.match(r"\s*(\d+)\s+(?:(<?\s*\d+\s*ms|[*])\s+){1,3}([\d.]+)", line)
            if match:
                hop_num = int(match.group(1))
                ip_match = re.search(r"(\d+\.\d+\.\d+\.\d+)\s*$", line)
                ip = ip_match.group(1) if ip_match else "*"
                latencies = re.findall(r"(\d+)\s*ms", line)
                latency = float(latencies[-1]) if latencies else 0.0
                hops.append({"hop": hop_num, "ip": ip, "latency_ms": latency})
            else:
                timeout_match = re.match(r"\s*(\d+)\s+\*\s+\*\s+\*", line)
                if timeout_match:
                    hops.append({
                        "hop": int(timeout_match.group(1)),
                        "ip": "*",
                        "latency_ms": 0.0,
                    })
    else:
        for line in output.splitlines():
            match = re.match(
                r"\s*(\d+)\s+([\d.]+)\s+([\d.]+)\s+ms\s+([\d.]+)\s+ms\s+([\d.]+)\s+ms",
                line,
            )
            if match:
                hop_num = int(match.group(1))
                ip = match.group(2)
                latencies = [float(match.group(i)) for i in range(3, 6)]
                hops.append({
                    "hop": hop_num,
                    "ip": ip,
                    "latency_ms": round(sum(latencies) / len(latencies), 2),
                })
            else:
                timeout_match = re.match(r"\s*(\d+)\s+\*\s+\*\s+\*", line)
                if timeout_match:
                    hops.append({
                        "hop": int(timeout_match.group(1)),
                        "ip": "*",
                        "latency_ms": 0.0,
                    })

    return {
        "status": "success",
        "target": target,
        "hops": hops,
        "total_hops": len(hops),
    }
