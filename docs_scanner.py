"""CLI tool to recursively scan Markdown documentation for AI-generated slop."""

import os
import json
import datetime
import commonmark
import click
from rich.console import Console
from rich.table import Table

from utils import HISTORY_FILE, calculate_slop_score

def extract_prose_from_markdown(md_content: str) -> str:
    """
    Parse markdown AST using commonmark and drop code blocks, inline code,
    html blocks, html inline elements, and images, returning only plain text prose.
    """
    parser = commonmark.Parser()
    ast = parser.parse(md_content)
    
    prose_parts = []
    walker = ast.walker()
    
    # Types of nodes containing code or HTML to exclude
    ignored_types = {'code_block', 'code', 'html_block', 'html_inline', 'image'}
    ignored_depth = 0
    
    for event in walker:
        node, entering = event
        
        if node.t in ignored_types:
            if entering:
                ignored_depth += 1
            else:
                ignored_depth -= 1
        else:
            if entering and ignored_depth == 0:
                if node.literal:
                    prose_parts.append(node.literal)
                    
    return " ".join(prose_parts)

@click.command()
@click.option('--target', required=True, type=click.Path(exists=True, file_okay=False, dir_okay=True), help='Directory containing markdown files to scan.')
def scan(target):
    """
    Scan markdown documentation files recursively to detect AI-generated slop.
    """
    console = Console()
    results = []
    
    for root, _, files in os.walk(target):
        for file in files:
            if file.endswith('.md'):
                file_path = os.path.join(root, file)
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                         content = f.read()
                except Exception as e:
                    console.print(f"[yellow]Skipping {file}: Failed to read ({e})[/yellow]")
                    continue
                
                prose = extract_prose_from_markdown(content)
                words = prose.split()
                word_count = len(words)
                
                if word_count < 40:
                    continue
                
                metrics = calculate_slop_score(prose)
                is_slop = metrics['is_slop']
                status = "🚨 DRIFT DETECTED" if is_slop else "✅ AUTHENTIC"

                results.append({
                    "path": file_path,
                    "word_count": word_count,
                    "metrics": metrics,
                    "status": status
                })
                
    if not results:
        console.print("[yellow]No markdown files with sufficient word count (>= 40) were found.[/yellow]")
        return
        
    # Append results to the pr_history.json file
    history_data = []
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                history_data = json.load(f)
        except Exception:
            history_data = []
            
    for r in results:
        m = r["metrics"]
        new_entry = {
            "track": "docs_kb",
            "timestamp": datetime.datetime.now().isoformat(),
            "repo": r["path"],
            "pr_number": None,
            "author": "system_audit",
            "entropy": round(m["char_entropy"], 4),
            "type_token_ratio": round(m["type_token_ratio"], 4),
            "compression": round(m["compression"], 4),
            "word_entropy": round(m["word_entropy"], 4),
            "char_entropy": round(m["char_entropy"], 4),
            "filler_count": m["filler_count"],
            "lines_added": r["word_count"],
            "structural_elements": 0,
            "status": r["status"]
        }
        history_data.append(new_entry)
        
    try:
        with open(HISTORY_FILE, "w") as f:
            json.dump(history_data, f, indent=2)
    except Exception as e:
        console.print(f"[red]Error writing to history file: {e}[/red]")
        
    # Display the final results table
    table = Table(title="Documentation Scan Results")
    table.add_column("File Path", style="cyan")
    table.add_column("Word Count", style="magenta")
    table.add_column("Compression Ratio", style="yellow")
    table.add_column("TTR", style="blue")
    table.add_column("Status", style="bold")
    
    for r in results:
        status_color = "red" if "DRIFT" in r["status"] else "green"
        safe_status = r["status"].replace("🚨 ", "").replace("✅ ", "")
        table.add_row(
            r["path"],
            str(r["word_count"]),
            f"{r['metrics']['compression']:.4f}",
            f"{r['metrics']['type_token_ratio']:.4f}",
            f"[{status_color}]{safe_status}[/{status_color}]"
        )
        
    console.print(table)

if __name__ == '__main__':
    scan()
