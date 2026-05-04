import { Network, AlertTriangle, FileSearch, Activity } from "lucide-react";
import { Button } from "@/components/ui/button";

interface QuickActionsProps {
  onAction: (question: string) => void;
}

const QUICK_ACTIONS = [
  {
    icon: Network,
    label: "查看拓扑",
    question: "请展示当前网络拓扑结构",
  },
  {
    icon: AlertTriangle,
    label: "故障排查",
    question: "帮我分析当前网络是否存在故障",
  },
  {
    icon: FileSearch,
    label: "日志分析",
    question: "分析最近的日志，找出异常",
  },
  {
    icon: Activity,
    label: "设备状态",
    question: "检查核心设备的运行状态",
  },
];

/**
 * 快捷操作组件
 * 提供常用问题的快速提问按钮
 */
export function QuickActions({ onAction }: QuickActionsProps) {
  return (
    <div className="flex flex-wrap gap-2">
      {QUICK_ACTIONS.map((action) => (
        <Button
          key={action.label}
          variant="outline"
          size="sm"
          className="gap-1.5"
          onClick={() => onAction(action.question)}
        >
          <action.icon className="h-3.5 w-3.5" />
          {action.label}
        </Button>
      ))}
    </div>
  );
}
