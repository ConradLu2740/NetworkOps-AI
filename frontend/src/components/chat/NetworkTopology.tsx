import { useMemo, useRef, useCallback } from "react";
import ForceGraph2D from "react-force-graph-2d";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

interface TopoNode {
  id: string;
  name: string;
  type: "router" | "switch" | "server" | "firewall" | "unknown";
  ip?: string;
  status?: string;
  val?: number;
}

interface TopoLink {
  source: string;
  target: string;
  label?: string;
  bandwidth?: string;
}

interface TopoData {
  nodes: TopoNode[];
  links: TopoLink[];
}

interface NetworkTopologyProps {
  data: TopoData;
  height?: number;
}

/**
 * 网络拓扑可视化组件
 * 基于 react-force-graph-2d 渲染交互式网络拓扑图
 * 支持节点拖拽、缩放、点击查看详情
 */
export default function NetworkTopology({ data, height = 500 }: NetworkTopologyProps) {
  const fgRef = useRef<any>(null);

  const graphData = useMemo(() => {
    const nodes = data.nodes.map((n) => ({
      ...n,
      val: n.val || 10,
    }));
    const links = data.links.map((l) => ({
      ...l,
      source: l.source,
      target: l.target,
    }));
    return { nodes, links };
  }, [data]);

  const getNodeColor = useCallback((node: TopoNode) => {
    const colorMap: Record<string, string> = {
      router: "#3b82f6",
      switch: "#22c55e",
      server: "#f59e0b",
      firewall: "#ef4444",
      unknown: "#6b7280",
    };
    return colorMap[node.type] || colorMap.unknown;
  }, []);

  const getNodeLabel = useCallback((node: TopoNode) => {
    let label = `${node.name}`;
    if (node.ip) label += `\n${node.ip}`;
    if (node.status) label += `\n状态: ${node.status}`;
    return label;
  }, []);

  const handleNodeClick = useCallback((node: any) => {
    fgRef.current?.centerAt(node.x, node.y, 500);
    fgRef.current?.zoom(2, 500);
  }, []);

  if (!data.nodes.length) {
    return (
      <Card>
        <CardContent className="flex items-center justify-center py-12">
          <p className="text-muted-foreground">暂无拓扑数据</p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          网络拓扑图
          <span className="text-sm font-normal text-muted-foreground">
            ({data.nodes.length} 个节点, {data.links.length} 条链路)
          </span>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div
          style={{ height }}
          className="border rounded-lg bg-slate-50 dark:bg-slate-900"
        >
          <ForceGraph2D
            ref={fgRef}
            graphData={graphData}
            nodeLabel={getNodeLabel}
            nodeColor={getNodeColor}
            nodeVal="val"
            nodeRelSize={6}
            linkDirectionalArrowLength={4}
            linkDirectionalArrowRelPos={1}
            linkCurvature={0.1}
            linkLabel="label"
            onNodeClick={handleNodeClick}
            cooldownTicks={100}
            enableNodeDrag={true}
            enableZoomInteraction={true}
            enablePanInteraction={true}
          />
        </div>
        <div className="flex gap-4 mt-3 text-xs text-muted-foreground">
          <span className="flex items-center gap-1">
            <span className="inline-block w-3 h-3 rounded-full bg-blue-500" />
            路由器
          </span>
          <span className="flex items-center gap-1">
            <span className="inline-block w-3 h-3 rounded-full bg-green-500" />
            交换机
          </span>
          <span className="flex items-center gap-1">
            <span className="inline-block w-3 h-3 rounded-full bg-amber-500" />
            服务器
          </span>
          <span className="flex items-center gap-1">
            <span className="inline-block w-3 h-3 rounded-full bg-red-500" />
            防火墙
          </span>
        </div>
      </CardContent>
    </Card>
  );
}
