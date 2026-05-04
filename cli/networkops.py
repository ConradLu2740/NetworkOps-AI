"""
NetworkOps AI CLI 工具
提供命令行方式与AI服务交互

使用方法:
    python networkops.py chat "如何排查OSPF故障？"
    python networkops.py chat "如何排查OSPF故障？" --stream
    python networkops.py doc upload ./config.txt
    python networkops.py log analyze ./logs.txt
"""

import os
import sys
import json
import mimetypes
from typing import Optional
from urllib.parse import quote

import click
import httpx
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.markdown import Markdown
from rich.live import Live

console = Console()

# 默认API地址
DEFAULT_API_URL = "http://localhost:8000"


class NetworkOpsClient:
    """
    NetworkOps AI HTTP客户端
    封装所有API调用
    """
    
    def __init__(self, base_url: str = DEFAULT_API_URL, api_key: str = None):
        self.base_url = base_url.rstrip('/')
        headers = {}
        if api_key:
            headers["X-API-Key"] = api_key
        self.client = httpx.Client(
            timeout=httpx.Timeout(connect=5.0, read=60.0, write=10.0, pool=5.0),
            headers=headers
        )
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.client.close()
        return False
    
    def close(self):
        """关闭HTTP客户端"""
        self.client.close()
    
    def health_check(self) -> dict:
        """检查服务健康状态"""
        resp = self.client.get(f"{self.base_url}/api/v1/health")
        resp.raise_for_status()
        return resp.json()
    
    def chat(self, question: str, session_id: Optional[str] = None) -> dict:
        """
        智能问答
        
        Args:
            question: 用户问题
            session_id: 会话ID（用于多轮对话）
        """
        payload = {"question": question}
        if session_id:
            payload["session_id"] = session_id
        
        resp = self.client.post(
            f"{self.base_url}/api/v1/chat",
            json=payload
        )
        resp.raise_for_status()
        return resp.json()
    
    def chat_stream(self, question: str, session_id: Optional[str] = None):
        """
        流式智能问答（SSE）
        
        Args:
            question: 用户问题
            session_id: 会话ID（用于多轮对话）
            
        Yields:
            dict: 事件数据 {"event": "token"|"sources"|"done"|"error", "data": {...}}
        """
        payload = {"question": question}
        if session_id:
            payload["session_id"] = session_id
        
        with self.client.stream(
            "POST",
            f"{self.base_url}/api/v1/chat/stream",
            json=payload,
            headers={"Accept": "text/event-stream"}
        ) as response:
            response.raise_for_status()
            
            current_event = None
            for line in response.iter_lines():
                line = line.strip()
                if line.startswith("event:"):
                    current_event = line[6:].strip()
                elif line.startswith("data:"):
                    data_str = line[5:].strip()
                    if data_str:
                        try:
                            data = json.loads(data_str)
                        except json.JSONDecodeError:
                            data = data_str
                    else:
                        data = ""
                    
                    yield {"event": current_event, "data": data}
    
    def upload_document(self, file_path: str, description: str = "") -> dict:
        """
        上传文档到知识库
        
        Args:
            file_path: 文件路径
            description: 文档描述
        """
        filename = os.path.basename(file_path)
        content_type = mimetypes.guess_type(file_path)[0] or "application/octet-stream"
        with open(file_path, "rb") as f:
            resp = self.client.post(
                f"{self.base_url}/api/v1/documents/upload",
                files={"file": (filename, f, content_type)},
                data={"description": description}
            )
        resp.raise_for_status()
        return resp.json()
    
    def list_documents(self) -> list:
        """获取文档列表"""
        resp = self.client.get(f"{self.base_url}/api/v1/documents")
        resp.raise_for_status()
        return resp.json()
    
    def get_document_stats(self) -> dict:
        """获取知识库统计信息"""
        resp = self.client.get(f"{self.base_url}/api/v1/documents/stats")
        resp.raise_for_status()
        return resp.json()
    
    def delete_document(self, filename: str) -> dict:
        """删除文档"""
        if any(c in filename for c in ('..', '/', '\\')):
            raise ValueError(f"非法文件名: {filename}")
        resp = self.client.delete(f"{self.base_url}/api/v1/documents/{quote(filename, safe='')}")
        resp.raise_for_status()
        return resp.json()
    
    def analyze_logs(self, logs: str, analysis_type: str = "anomaly") -> dict:
        """
        分析日志
        
        Args:
            logs: 日志内容
            analysis_type: 分析类型 (anomaly/summary/root_cause)
        """
        resp = self.client.post(
            f"{self.base_url}/api/v1/logs/analyze",
            json={"logs": logs, "analysis_type": analysis_type}
        )
        resp.raise_for_status()
        return resp.json()
    
    def close(self):
        """关闭HTTP客户端"""
        self.client.close()


# ============================================
# Click命令组
# ============================================

@click.group()
@click.version_option(version='0.2.0', prog_name='NetworkOps AI CLI')
@click.option('--api-url', default=DEFAULT_API_URL, help='API服务地址')
@click.option('--api-key', envvar='NETWORKOPS_API_KEY', default=None, help='API认证密钥（也可通过 NETWORKOPS_API_KEY 环境变量设置）')
@click.option('--debug', is_flag=True, help='调试模式')
@click.pass_context
def cli(ctx, api_url: str, api_key: str, debug: bool):
    """
    NetworkOps AI CLI - 智能网络运维助手
    
    示例:
        \b
        networkops chat "如何排查OSPF故障？"
        networkops chat "如何排查OSPF故障？" --api-key your_key
        networkops doc upload ./config.txt
        networkops log analyze ./router.log
    """
    ctx.ensure_object(dict)
    client = NetworkOpsClient(api_url, api_key)
    ctx.obj['client'] = client
    ctx.obj['debug'] = debug
    ctx.call_on_close(client.close)


# ============================================
# chat 命令
# ============================================

@cli.command()
@click.argument('question')
@click.option('--session', '-s', help='会话ID（用于多轮对话）')
@click.option('--stream', is_flag=True, help='流式输出（实时显示AI回复）')
@click.option('--agent', '-a', is_flag=True, help='Agent模式（AI可主动调用工具诊断）')
@click.pass_context
def chat(ctx, question: str, session: Optional[str], stream: bool, agent: bool):
    """
    智能问答 - 向AI提问网络运维问题
    
    示例:
        \b
        networkops chat "如何排查OSPF邻居起不来？"
        networkops chat "BGP和OSPF有什么区别？" --session demo_001
        networkops chat "详细解释OSPF的DR选举过程" --stream
        networkops chat "查看Core-SW1的接口配置" --agent
    """
    client = ctx.obj['client']
    
    try:
        if agent:
            _chat_agent(client, question, session)
        elif stream:
            _chat_stream(client, question, session)
        else:
            _chat_normal(client, question, session)
    except Exception as e:
        console.print(f"[bold red]错误: {e}[/bold red]")
        if ctx.obj['debug']:
            raise


def _chat_normal(client: NetworkOpsClient, question: str, session: Optional[str]):
    """普通问答模式"""
    with console.status("[bold green]AI正在思考..."):
        result = client.chat(question, session)
    
    console.print(Panel(
        Markdown(result.get('answer', '未收到有效回答')),
        title="[bold blue]AI回答",
        border_style="blue"
    ))
    
    if result.get('sources'):
        console.print(f"\n[dim]参考来源: {len(result['sources'])} 条相关文档[/dim]")
    
    if session:
        console.print(f"\n[dim]会话ID: {session}[/dim]")


def _chat_stream(client: NetworkOpsClient, question: str, session: Optional[str]):
    """流式问答模式"""
    full_answer = ""
    sources = []
    
    console.print("[bold green]AI正在回答...[/bold green]\n")
    
    for event in client.chat_stream(question, session):
        if event["event"] == "token":
            content = event["data"].get("content", "")
            console.print(content, end="", highlight=False)
            full_answer += content
        elif event["event"] == "sources":
            sources = event["data"].get("sources", [])
        elif event["event"] == "error":
            error_msg = event["data"].get("message", "未知错误")
            console.print(f"\n\n[bold red]错误: {error_msg}[/bold red]")
            return
        elif event["event"] == "done":
            break
    
    console.print()
    
    if sources:
        console.print(f"\n[dim]参考来源: {len(sources)} 条相关文档[/dim]")
    
    if session:
        console.print(f"[dim]会话ID: {session}[/dim]")


def _chat_agent(client: NetworkOpsClient, question: str, session: Optional[str]):
    """Agent模式问答（支持工具调用）"""
    console.print("[bold green]Agent模式启动，AI正在诊断...[/bold green]\n")
    
    try:
        payload = {"question": question, "use_tools": True}
        if session:
            payload["session_id"] = session
        
        resp = client.client.post(
            f"{client.base_url}/api/v1/chat/agent",
            json=payload
        )
        resp.raise_for_status()
        result = resp.json()
    except Exception as e:
        console.print(f"[bold red]错误: {e}[/bold red]")
        return
    
    if result.get("tool_calls"):
        console.print(Panel(
            "\n".join([
                f"[cyan]{tc['tool']}[/cyan]({json.dumps(tc['arguments'], ensure_ascii=False)})"
                for tc in result["tool_calls"]
            ]),
            title="[bold yellow]AI调用的工具",
            border_style="yellow"
        ))
    
    console.print(Panel(
        Markdown(result.get("answer", "未收到有效回答")),
        title="[bold blue]AI诊断结果",
        border_style="blue"
    ))
    
    if result.get("sources"):
        console.print(f"\n[dim]参考来源: {len(result['sources'])} 条相关文档[/dim]")
    
    if session:
        console.print(f"[dim]会话ID: {session}[/dim]")


# ============================================
# doc 命令组
# ============================================

@cli.group()
def doc():
    """文档管理 - 上传、查看、删除知识库文档"""
    pass


@doc.command('upload')
@click.argument('file_path', type=click.Path(exists=True))
@click.option('--description', '-d', default='', help='文档描述')
@click.pass_context
def doc_upload(ctx, file_path: str, description: str):
    """
    上传文档到知识库
    
    示例:
        \b
        networkops doc upload ./ospf_config.txt
        networkops doc upload ./bgp_guide.md --description "BGP配置指南"
    """
    client = ctx.obj['client']
    
    try:
        with console.status("[bold green]正在上传文档..."):
            result = client.upload_document(file_path, description)
        
        if result['status'] == 'success':
            console.print(f"[bold green]✓[/bold green] 文档上传成功")
            console.print(f"  文件名: {result['document']['filename']}")
            console.print(f"  大小: {result['document']['size']} bytes")
            console.print(f"  分块: {result['chunks_added']} chunks")
        else:
            console.print(f"[bold yellow]![/bold yellow] {result['message']}")
            
    except Exception as e:
        console.print(f"[bold red]错误: {e}[/bold red]")
        if ctx.obj['debug']:
            raise


@doc.command('list')
@click.pass_context
def doc_list(ctx):
    """列出知识库中的所有文档"""
    client = ctx.obj['client']
    
    try:
        with console.status("[bold green]正在获取文档列表..."):
            docs = client.list_documents()
        
        if not docs:
            console.print("[dim]知识库为空[/dim]")
            return
        
        table = Table(title="知识库文档列表")
        table.add_column("序号", style="cyan", width=6)
        table.add_column("文件名", style="green")
        table.add_column("大小", style="yellow", justify="right")
        table.add_column("状态", style="blue")
        table.add_column("上传时间", style="dim")
        
        for i, doc in enumerate(docs, 1):
            table.add_row(
                str(i),
                doc['filename'],
                f"{doc['size']} B",
                doc['status'],
                doc['upload_time'][:19]
            )
        
        console.print(table)
        console.print(f"\n共 {len(docs)} 个文档")
        
    except Exception as e:
        console.print(f"[bold red]错误: {e}[/bold red]")
        if ctx.obj['debug']:
            raise


@doc.command('delete')
@click.argument('filename')
@click.confirmation_option(prompt='确定要删除这个文档吗？')
@click.pass_context
def doc_delete(ctx, filename: str):
    """删除知识库中的文档"""
    client = ctx.obj['client']
    
    try:
        result = client.delete_document(filename)
        console.print(f"[bold green]✓[/bold green] {result['message']}")
    except Exception as e:
        console.print(f"[bold red]错误: {e}[/bold red]")
        if ctx.obj['debug']:
            raise


# ============================================
# kb 命令组（知识库管理）
# ============================================

@cli.group()
def kb():
    """知识库管理 - 重建索引、查看统计"""
    pass


@kb.command('rebuild')
@click.confirmation_option(prompt='重建索引将清除现有向量数据，确定继续吗？')
@click.pass_context
def kb_rebuild(ctx):
    """
    重建知识库索引
    
    清除现有向量数据，重新加载 knowledge_base/ 目录下的所有文档。
    适用于更换 Embedding 模型后重建索引。
    
    示例:
        \b
        networkops kb rebuild
    """
    import shutil
    from pathlib import Path
    
    client = ctx.obj['client']
    
    try:
        import sys
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        
        # 1. 删除现有向量数据库
        vector_db_path = Path("data/vector_db")
        if vector_db_path.exists():
            shutil.rmtree(vector_db_path)
            console.print("[bold yellow][OK][/bold yellow] 已清除向量数据库: {}".format(vector_db_path))
        
        # 2. 重新上传 knowledge_base/ 下的所有文档
        kb_path = Path("knowledge_base")
        if not kb_path.exists():
            console.print("[bold red][FAIL] 知识库目录不存在: {}[/bold red]".format(kb_path))
            return
        
        files = list(kb_path.glob("*"))
        if not files:
            console.print("[bold yellow][WARN] 知识库目录为空: {}[/bold yellow]".format(kb_path))
            return
        
        console.print("[bold green]开始重建索引，共 {} 个文件...[/bold green]".format(len(files)))
        
        for file_path in files:
            if file_path.is_file():
                with console.status("[bold green]正在上传 {}...[/bold green]".format(file_path.name)):
                    result = client.upload_document(str(file_path), description="知识库文档: {}".format(file_path.name))
                if result['status'] == 'success':
                    console.print("[bold green][OK][/bold green] {} ({} chunks)".format(file_path.name, result['chunks_added']))
                else:
                    console.print("[bold yellow][WARN][/bold yellow] {}: {}".format(file_path.name, result['message']))
        
        console.print("\n[bold green][DONE] 索引重建完成！[/bold green]")
        
    except Exception as e:
        console.print("[bold red]错误: {}[/bold red]".format(e))
        if ctx.obj['debug']:
            raise


@kb.command('stats')
@click.pass_context
def kb_stats(ctx):
    """查看知识库统计信息"""
    client = ctx.obj['client']
    
    try:
        result = client.get_document_stats()
        
        table = Table(title="知识库统计")
        table.add_column("项目", style="cyan")
        table.add_column("数值", style="green")
        
        table.add_row("文档数量", str(result.get('total_documents', 0)))
        table.add_row("向量数量", str(result.get('total_vectors', 0)))
        table.add_row("BM25索引数", str(result.get('bm25_index_size', 0)))
        table.add_row("Embedding模型", result.get('embedding_model', 'N/A'))
        
        console.print(table)
        
    except Exception as e:
        console.print(f"[bold red]错误: {e}[/bold red]")


# ============================================
# log 命令组
# ============================================

@cli.group()
def log():
    """日志分析 - 上传、分析网络设备日志"""
    pass


@log.command('analyze')
@click.argument('file_path', type=click.Path(exists=True))
@click.option('--type', 'analysis_type', 
              type=click.Choice(['anomaly', 'summary', 'root_cause']),
              default='anomaly',
              help='分析类型')
@click.pass_context
def log_analyze(ctx, file_path: str, analysis_type: str):
    """
    分析网络设备日志
    
    示例:
        \b
        networkops log analyze ./router.log
        networkops log analyze ./switch.log --type root_cause
    """
    client = ctx.obj['client']
    
    try:
        # 检查文件大小（限制10MB）
        file_size = os.path.getsize(file_path)
        if file_size > 10 * 1024 * 1024:
            console.print(f"[bold red]✗ 文件过大 ({file_size / 1024 / 1024:.1f}MB)，最大支持10MB[/bold red]")
            return
        
        # 读取日志文件
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            logs = f.read()
        
        console.print(f"[dim]读取日志文件: {file_path} ({len(logs)} 字符)[/dim]\n")
        
        with console.status(f"[bold green]正在进行{analysis_type}分析..."):
            result = client.analyze_logs(logs, analysis_type)
        
        # 显示分析结果
        type_names = {
            'anomaly': '异常检测',
            'summary': '日志摘要',
            'root_cause': '根因分析'
        }
        
        console.print(Panel(
            Markdown(result['result']),
            title=f"[bold blue]{type_names.get(analysis_type, analysis_type)}结果",
            border_style="blue"
        ))
        
        # 显示检测到的异常
        if result.get('anomalies'):
            console.print(f"\n[bold red]检测到 {len(result['anomalies'])} 个异常:[/bold red]")
            for anomaly in result['anomalies']:
                severity_color = "red" if anomaly['severity'] == 'high' else "yellow"
                console.print(f"  [{severity_color}]{anomaly['severity'].upper()}[/{severity_color}] 第{anomaly['line_number']}行: {anomaly['content'][:60]}...")
        
    except Exception as e:
        console.print(f"[bold red]错误: {e}[/bold red]")
        if ctx.obj['debug']:
            raise


# ============================================
# status 命令
# ============================================

@cli.command()
@click.pass_context
def status(ctx):
    """检查服务状态"""
    client = ctx.obj['client']
    
    try:
        result = client.health_check()
        
        table = Table(title="NetworkOps AI 服务状态")
        table.add_column("项目", style="cyan")
        table.add_column("状态", style="green")
        
        table.add_row("服务状态", result.get('status', 'N/A'))
        table.add_row("服务名称", result.get('service', 'N/A'))
        table.add_row("版本", result.get('version', 'N/A'))
        components = result.get('components', {})
        table.add_row("RAG引擎", components.get('rag_engine', 'N/A'))
        ts = result.get('timestamp', '')
        table.add_row("时间", ts[:19] if len(ts) >= 19 else ts)
        
        console.print(table)
        
    except Exception as e:
        console.print(f"[bold red]✗ 服务连接失败: {e}[/bold red]")
        console.print(f"[dim]请检查服务是否运行在 {client.base_url}[/dim]")


# ============================================
# interactive 命令
# ============================================

@cli.command()
@click.pass_context
def interactive(ctx):
    """
    交互式对话模式
    
    进入持续对话模式，可以连续提问
    """
    client = ctx.obj['client']
    session_id = "cli_session"
    
    console.print(Panel(
        "[bold green]NetworkOps AI 交互模式[/bold green]\n"
        "输入问题开始对话，输入 'exit' 或 'quit' 退出",
        title="欢迎",
        border_style="green"
    ))
    
    while True:
        try:
            # 获取用户输入
            question = console.input("\n[bold blue]你:[/bold blue] ")
            
            if question.lower() in ('exit', 'quit', 'q'):
                console.print("[dim]再见！[/dim]")
                break
            
            if not question.strip():
                continue
            
            # 调用API
            with console.status("[bold green]AI思考中..."):
                result = client.chat(question, session_id)
            
            # 显示回答
            console.print(Panel(
                Markdown(result.get('answer', '未收到有效回答')),
                title="[bold green]AI[/bold green]",
                border_style="green"
            ))
            
        except KeyboardInterrupt:
            console.print("\n[dim]再见！[/dim]")
            break
        except Exception as e:
            console.print(f"[bold red]错误: {e}[/bold red]")


# ============================================
# 主入口
# ============================================

if __name__ == '__main__':
    cli()
