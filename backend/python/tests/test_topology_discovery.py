"""
LLDP/CDP 拓扑发现单元测试

测试 LLDP TLV 解析、CDP TLV 解析、拓扑数据库操作。
"""

import time
import pytest
from app.core.topology_discovery import (
    parse_lldp_tlvs, parse_cdp_tlvs, TopologyDatabase, NeighborInfo,
    LLDP_TLV_TYPES, CDP_TLV_TYPES, CDP_CAPABILITIES,
)


class TestLLDPParsing:
    """LLDP TLV 解析测试"""

    def test_tlv_type_names(self):
        assert LLDP_TLV_TYPES[1] == "chassis_id"
        assert LLDP_TLV_TYPES[2] == "port_id"
        assert LLDP_TLV_TYPES[5] == "system_name"

    def test_parse_empty(self):
        result = parse_lldp_tlvs(b'\x00\x00')
        assert result["protocol"] == "LLDP"
        assert len(result["raw_tlvs"]) == 0

    def test_parse_system_name_tlv(self):
        data = bytes([
            0x0A, 0x06,
            ord('r'), ord('o'), ord('u'), ord('t'), ord('e'), ord('r'),
            0x00, 0x00
        ])
        result = parse_lldp_tlvs(data)
        assert len(result["raw_tlvs"]) >= 1
        name_tlv = result["raw_tlvs"][0]
        assert name_tlv["name"] == "system_name"
        assert name_tlv["parsed"]["value"] == "router"


class TestCDPParsing:
    """CDP TLV 解析测试"""

    def test_tlv_type_names(self):
        assert CDP_TLV_TYPES[1] == "device_id"
        assert CDP_TLV_TYPES[6] == "platform"

    def test_capabilities_names(self):
        assert CDP_CAPABILITIES[0x01] == "Router"
        assert CDP_CAPABILITIES[0x08] == "Switch"

    def test_parse_empty(self):
        data = bytes([2, 180, 0x00, 0x00])
        result = parse_cdp_tlvs(data)
        assert result["protocol"] == "CDP"
        assert result["version"] == 2
        assert result["ttl"] == 180

    def test_parse_device_id_tlv(self):
        data = bytes([2, 180, 0x00, 0x00])
        data += bytes([0x00, 0x01, 0x00, 0x0E])
        data += b'Switch-01\x00'
        result = parse_cdp_tlvs(data)
        found = False
        for tlv in result["raw_tlvs"]:
            if tlv["name"] == "device_id":
                assert tlv["parsed"]["value"] == "Switch-01"
                found = True
        assert found


class TestTopologyDatabase:
    """拓扑数据库操作测试"""

    def test_add_neighbor(self):
        db = TopologyDatabase()
        n = NeighborInfo(
            local_device="Switch-01", local_port="Gi0/1",
            protocol="LLDP", chassis_id="aa:bb:cc:dd:ee:ff",
            port_id="Gi0/2", system_name="Switch-02",
        )
        key = db.add_neighbor(n)
        assert "Switch-01" in key
        assert "Gi0/1" in key

    def test_get_neighbors_all(self):
        db = TopologyDatabase()
        db.add_neighbor(NeighborInfo(local_device="A", local_port="p1", chassis_id="c1"))
        db.add_neighbor(NeighborInfo(local_device="B", local_port="p2", chassis_id="c2"))
        assert len(db.get_neighbors()) == 2

    def test_get_neighbors_filtered(self):
        db = TopologyDatabase()
        db.add_neighbor(NeighborInfo(local_device="A", local_port="p1", chassis_id="c1"))
        db.add_neighbor(NeighborInfo(local_device="B", local_port="p2", chassis_id="c2"))
        assert len(db.get_neighbors("A")) == 1

    def test_update_existing(self):
        db = TopologyDatabase()
        n1 = NeighborInfo(local_device="A", local_port="p1", chassis_id="c1", system_name="old")
        db.add_neighbor(n1)
        n2 = NeighborInfo(local_device="A", local_port="p1", chassis_id="c1", system_name="new")
        db.add_neighbor(n2)
        assert len(db.get_neighbors()) == 1
        assert db.get_neighbors()[0]["system_name"] == "new"

    def test_topology_map(self):
        db = TopologyDatabase()
        db.add_neighbor(NeighborInfo(
            local_device="SW1", local_port="Gi0/1",
            chassis_id="c1", system_name="SW2",
        ))
        topo = db.get_topology_map()
        assert len(topo["nodes"]) == 2
        assert len(topo["links"]) == 1

    def test_remove_expired(self):
        db = TopologyDatabase()
        n = NeighborInfo(local_device="A", local_port="p1", chassis_id="c1")
        n.last_seen = time.time() - 7200
        db._neighbors["test"] = n
        removed = db.remove_expired(max_age=3600)
        assert removed == 1
        assert len(db.get_neighbors()) == 0

    def test_stats(self):
        db = TopologyDatabase()
        db.add_neighbor(NeighborInfo(local_device="A", local_port="p1", protocol="LLDP", chassis_id="c1"))
        stats = db.get_stats()
        assert stats["total_neighbors"] == 1
        assert "LLDP" in stats["protocols"]
