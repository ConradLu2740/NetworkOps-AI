"""
WebSocket日志流模块
提供实时日志推送能力
"""

import json
import time
import logging
from typing import Set
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

logger = logging.getLogger("networkops.ws_logs")

router = APIRouter()

_connected_clients: Set[WebSocket] = set()
_log_buffer: list = []
MAX_BUFFER_SIZE = 1000


async def broadcast_log(log_entry: dict):
    """向所有已连接的WebSocket客户端广播日志"""
    _log_buffer.append(log_entry)
    if len(_log_buffer) > MAX_BUFFER_SIZE:
        _log_buffer.pop(0)

    if not _connected_clients:
        return

    message = json.dumps(log_entry, ensure_ascii=False)
    disconnected = set()

    for client in _connected_clients:
        try:
            await client.send_text(message)
        except Exception:
            disconnected.add(client)

    _connected_clients.difference_update(disconnected)


@router.websocket("/logs/stream")
async def log_stream(websocket: WebSocket):
    """WebSocket日志流端点"""
    await websocket.accept()
    _connected_clients.add(websocket)
    logger.info(f"WebSocket客户端已连接，当前连接数: {len(_connected_clients)}")

    if _log_buffer:
        recent = _log_buffer[-50:]
        for entry in recent:
            try:
                await websocket.send_text(json.dumps(entry, ensure_ascii=False))
            except Exception:
                break

    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text(json.dumps({"type": "pong", "timestamp": time.time()}))
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error(f"WebSocket异常: {e}")
    finally:
        _connected_clients.discard(websocket)
        logger.info(f"WebSocket客户端已断开，当前连接数: {len(_connected_clients)}")


@router.get("/logs/stream/status")
async def stream_status():
    """获取WebSocket日志流状态"""
    return {
        "connected_clients": len(_connected_clients),
        "buffer_size": len(_log_buffer),
        "max_buffer_size": MAX_BUFFER_SIZE
    }
