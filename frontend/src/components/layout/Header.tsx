import { Sun, Moon, Monitor, Wifi, WifiOff } from "lucide-react";
import { useTheme } from "@/hooks/useTheme";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";

interface HeaderProps {
  healthStatus?: "healthy" | "degraded" | "unhealthy" | "unknown";
}

export function Header({ healthStatus = "unknown" }: HeaderProps) {
  const { theme, setTheme } = useTheme();

  const statusConfig = {
    healthy: { label: "正常", variant: "success" as const, icon: Wifi },
    degraded: { label: "降级", variant: "warning" as const, icon: Wifi },
    unhealthy: { label: "异常", variant: "destructive" as const, icon: WifiOff },
    unknown: { label: "未知", variant: "secondary" as const, icon: WifiOff },
  };

  const status = statusConfig[healthStatus];
  const StatusIcon = status.icon;

  return (
    <header className="flex h-14 items-center justify-between border-b px-6">
      <div className="flex items-center gap-4">
        <h1 className="text-lg font-semibold">NetworkOps AI 控制台</h1>
      </div>

      <div className="flex items-center gap-4">
        <TooltipProvider>
          <Tooltip>
            <TooltipTrigger asChild>
              <div className="flex items-center gap-2">
                <StatusIcon className="h-4 w-4" />
                <Badge variant={status.variant}>{status.label}</Badge>
              </div>
            </TooltipTrigger>
            <TooltipContent>
              <p>系统状态：{status.label}</p>
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon">
              {theme === "light" && <Sun className="h-5 w-5" />}
              {theme === "dark" && <Moon className="h-5 w-5" />}
              {theme === "system" && <Monitor className="h-5 w-5" />}
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onClick={() => setTheme("light")}>
              <Sun className="mr-2 h-4 w-4" />
              <span>浅色</span>
            </DropdownMenuItem>
            <DropdownMenuItem onClick={() => setTheme("dark")}>
              <Moon className="mr-2 h-4 w-4" />
              <span>深色</span>
            </DropdownMenuItem>
            <DropdownMenuItem onClick={() => setTheme("system")}>
              <Monitor className="mr-2 h-4 w-4" />
              <span>跟随系统</span>
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}
