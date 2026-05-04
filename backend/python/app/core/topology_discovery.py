"""
LLDP/CDP 网络拓扑自动发现模块

解析 LLDP（链路层发现协议）和 CDP（思科发现协议）数据，
维护设备邻居关系数据库，支持拓扑查询和可视化。
"""

import json
import os
import time
import logging
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field, asdict

logger = logging.getLogger(__name__)

LLDP_TLV_TYPES = {
    0: "end",
    1: "chassis_id",
    2: "port_id",
    3: "ttl",
    4: "port_description",
    5: "system_name",
    6: "system_description",
    7: "system_capabilities",
    8: "management_address",
    127: "organization_specific",
}

LLDP_CHASSIS_ID_SUBTYPES = {
    1: "chassis_component",
    2: "interface_alias",
    3: "port_component",
    4: "mac_address",
    5: "network_address",
    6: "interface_name",
    7: "local",
}

CDP_TLV_TYPES = {
    1: "device_id",
    2: "address",
    3: "port_id",
    4: "capabilities",
    5: "software_version",
    6: "platform",
    7: "ip_prefix",
    8: "vtp_domain",
    9: "native_vlan",
    10: "duplex",
    11: "trust_bitmap",
    12: "untrusted_port_cos",
    13: "system_name",
    14: "system_object_id",
    15: "management_address",
    22: "management_vlan",
}

CDP_CAPABILITIES = {
    0x01: "Router",
    0x02: "Transparent_Bridge",
    0x04: "Source_Route_Bridge",
    0x08: "Switch",
    0x10: "Host",
    0x20: "IGMP",
    0x40: "Repeater",
}


@dataclass
class NeighborInfo:
    """设备邻居信息"""
    local_device: str = ""
    local_port: str = ""
    protocol: str = ""
    chassis_id: str = ""
    port_id: str = ""
    system_name: str = ""
    system_description: str = ""
    management_address: str = ""
    platform: str = ""
    capabilities: str = ""
    ttl: int = 0
    discovered_at: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)


def parse_lldp_tlvs(data: bytes) -> Dict[str, Any]:
    """
    解析 LLDP TLV 数据
    
    Args:
        data: LLDP PDU 原始字节数据
        
    Returns:
        解析后的 LLDP 信息字典
    """
    result = {
        "protocol": "LLDP",
        "tlvs": {},
        "raw_tlvs": [],
    }
    
    offset = 0
    while offset < len(data) - 1:
        tlv_type = (data[offset] >> 1) & 0x7F
        tlv_length = ((data[offset] & 0x01) << 8) | data[offset + 1]
        offset += 2
        
        if tlv_type == 0:
            break
        
        if offset + tlv_length > len(data):
            break
        
        value = data[offset:offset + tlv_length]
        offset += tlv_length
        
        tlv_name = LLDP_TLV_TYPES.get(tlv_type, f"unknown({tlv_type})")
        
        parsed = _parse_lldp_tlv(tlv_type, value)
        result["raw_tlvs"].append({
            "type": tlv_type,
            "name": tlv_name,
            "length": tlv_length,
            "parsed": parsed,
        })
        
        if tlv_type in (1, 2, 4, 5, 6, 8):
            result["tlvs"][tlv_name] = parsed.get("value", "")
    
    return result


def _parse_lldp_tlv(tlv_type: int, value: bytes) -> Dict[str, Any]:
    """解析单个 LLDP TLV"""
    result = {"type": tlv_type, "name": LLDP_TLV_TYPES.get(tlv_type, "unknown")}
    
    if tlv_type == 1:
        if len(value) > 1:
            subtype = value[0]
            result["subtype"] = LLDP_CHASSIS_ID_SUBTYPES.get(subtype, f"unknown({subtype})")
            if subtype == 4:
                result["value"] = ':'.join(f'{b:02x}' for b in value[1:7])
            elif subtype == 5:
                result["value"] = '.'.join(str(b) for b in value[2:6])
            else:
                result["value"] = value[1:].decode('utf-8', errors='replace').rstrip('\x00')
    
    elif tlv_type == 2:
        if len(value) > 1:
            subtype = value[0]
            result["subtype"] = subtype
            result["value"] = value[1:].decode('utf-8', errors='replace').rstrip('\x00')
    
    elif tlv_type == 3:
        result["value"] = int.from_bytes(value[:2], 'big') if len(value) >= 2 else 0
    
    elif tlv_type in (4, 5, 6):
        result["value"] = value.decode('utf-8', errors='replace').rstrip('\x00')
    
    elif tlv_type == 8:
        if len(value) > 6:
            addr_len = value[0]
            addr_subtype = value[1]
            if addr_subtype == 1 and addr_len >= 5:
                result["value"] = '.'.join(str(b) for b in value[2:6])
            else:
                result["value"] = value[2:2 + addr_len - 1].hex()
    
    else:
        result["value"] = value.hex()
    
    return result


def parse_cdp_tlvs(data: bytes) -> Dict[str, Any]:
    """
    解析 CDP TLV 数据
    
    Args:
        data: CDP PDU 原始字节数据
        
    Returns:
        解析后的 CDP 信息字典
    """
    result = {
        "protocol": "CDP",
        "version": data[0] if len(data) > 0 else 0,
        "ttl": data[1] if len(data) > 1 else 0,
        "tlvs": {},
        "raw_tlvs": [],
    }
    
    checksum = int.from_bytes(data[2:4], 'big') if len(data) > 3 else 0
    
    offset = 4
    while offset < len(data) - 3:
        tlv_type = int.from_bytes(data[offset:offset + 2], 'big')
        tlv_length = int.from_bytes(data[offset + 2:offset + 4], 'big')
        offset += 4
        
        if tlv_length < 4:
            break
        
        value_len = tlv_length - 4
        if offset + value_len > len(data):
            break
        
        value = data[offset:offset + value_len]
        offset += value_len
        
        tlv_name = CDP_TLV_TYPES.get(tlv_type, f"unknown({tlv_type})")
        parsed = _parse_cdp_tlv(tlv_type, value)
        result["raw_tlvs"].append({
            "type": tlv_type,
            "name": tlv_name,
            "length": tlv_length,
            "parsed": parsed,
        })
        
        if tlv_type in (1, 3, 5, 6, 15):
            result["tlvs"][tlv_name] = parsed.get("value", "")
    
    return result


def _parse_cdp_tlv(tlv_type: int, value: bytes) -> Dict[str, Any]:
    """解析单个 CDP TLV"""
    result = {"type": tlv_type, "name": CDP_TLV_TYPES.get(tlv_type, "unknown")}
    
    if tlv_type in (1, 3, 5, 6, 13):
        result["value"] = value.decode('utf-8', errors='replace').rstrip('\x00')
    
    elif tlv_type == 4:
        if len(value) >= 4:
            caps = int.from_bytes(value[:4], 'big')
            caps_list = [name for bit, name in CDP_CAPABILITIES.items() if caps & bit]
            result["value"] = ', '.join(caps_list) if caps_list else f"0x{caps:08x}"
        else:
            result["value"] = value.hex()
    
    elif tlv_type == 15:
        if len(value) > 5:
            addr_len = int.from_bytes(value[4:6], 'big')
            if len(value) >= 10 and value[6] == 1:
                result["value"] = '.'.join(str(b) for b in value[8:12])
            else:
                result["value"] = value[8:8 + addr_len].hex() if len(value) >= 8 + addr_len else value.hex()
        else:
            result["value"] = value.hex()
    
    elif tlv_type == 10:
        result["value"] = "full" if len(value) > 0 and value[0] == 1 else "half"
    
    else:
        result["value"] = value.hex()
    
    return result


class TopologyDatabase:
    """
    拓扑邻居关系数据库
    
    维护所有发现的设备邻居关系，支持增删查改。
    """
    
    def __init__(self):
        self._neighbors: Dict[str, NeighborInfo] = {}
    
    def add_neighbor(self, neighbor: NeighborInfo) -> str:
        """
        添加或更新邻居关系
        
        Args:
            neighbor: 邻居信息
            
        Returns:
            邻居关系键名
        """
        key = f"{neighbor.local_device}:{neighbor.local_port}:{neighbor.chassis_id}"
        existing = self._neighbors.get(key)
        if existing:
            neighbor.discovered_at = existing.discovered_at
            neighbor.last_seen = time.time()
        self._neighbors[key] = neighbor
        return key
    
    def get_neighbors(self, device_name: str = None) -> List[Dict[str, Any]]:
        """
        获取邻居列表
        
        Args:
            device_name: 可选，指定本地设备名过滤
            
        Returns:
            邻居信息列表
        """
        if device_name:
            filtered = [
                asdict(n) for n in self._neighbors.values()
                if n.local_device.lower() == device_name.lower()
            ]
        else:
            filtered = [asdict(n) for n in self._neighbors.values()]
        
        filtered.sort(key=lambda x: x.get("last_seen", 0), reverse=True)
        return filtered
    
    def get_topology_map(self) -> Dict[str, Any]:
        """
        获取拓扑可视化数据（nodes + links 格式）
        
        Returns:
            包含 nodes 和 links 的拓扑数据
        """
        devices = set()
        links = []
        
        for n in self._neighbors.values():
            devices.add(n.local_device)
            if n.system_name:
                devices.add(n.system_name)
            elif n.chassis_id:
                devices.add(n.chassis_id)
            
            remote = n.system_name or n.chassis_id or "unknown"
            links.append({
                "source": n.local_device,
                "source_port": n.local_port,
                "target": remote,
                "target_port": n.port_id,
                "protocol": n.protocol,
                "management_address": n.management_address,
            })
        
        nodes = [
            {"id": name, "label": name, "type": "switch"}
            for name in sorted(devices)
        ]
        
        return {"nodes": nodes, "links": links}
    
    def remove_expired(self, max_age: int = 3600) -> int:
        """移除过期的邻居记录"""
        now = time.time()
        expired = [
            key for key, n in self._neighbors.items()
            if now - n.last_seen > max_age
        ]
        for key in expired:
            del self._neighbors[key]
        return len(expired)
    
    def get_stats(self) -> Dict[str, Any]:
        """获取拓扑数据库统计"""
        return {
            "total_neighbors": len(self._neighbors),
            "devices": list(set(n.local_device for n in self._neighbors.values())),
            "protocols": list(set(n.protocol for n in self._neighbors.values())),
        }


topology_db = TopologyDatabase()
