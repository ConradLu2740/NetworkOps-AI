import { cn } from "@/lib/utils"

/**
 * Skeleton 骨架屏组件
 * 用于数据加载时的占位展示，提升 perceived performance
 */
function Skeleton({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn("animate-pulse rounded-md bg-muted", className)}
      {...props}
    />
  )
}

export { Skeleton }
