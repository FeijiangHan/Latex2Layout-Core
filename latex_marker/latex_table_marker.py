"""Insert layout markers into LaTeX table environments.

Author: Feijiang Han
Copyright (c) 2026
"""

import re
from pathlib import Path
from typing import List, Tuple, Optional
from dataclasses import dataclass

@dataclass
class TableMatch:
    """Store information about a matched table"""
    start: int
    end: int
    content: str
    is_textwidth: bool
    index: int
    caption_pos: Optional[Tuple[int, int]] = None

class LatexTableMarker:
    """Insert fbox markers into LaTeX tables"""
    
    def __init__(self):
        # 简化模式匹配
        self.table_pattern = re.compile(r'\\begin\{table\*?\}.*?\\end\{table\*?\}', re.DOTALL)
        # 修改 caption 模式以匹配 caption 和 mycaption
        self.caption_pattern = re.compile(r'\\(?:caption|mycaption)\{', re.DOTALL)
        self.center_pattern = re.compile(r'(\\begin\{center\}|\\centering)', re.DOTALL)
        # 修改 tabular 模式以匹配所有 tabular 变体
        self.tabular_pattern = re.compile(
            r'\\begin\{(tabular\*?|tabu|tabularx|tabulary)[^}]*\}.*?\\end\{\1\}',
            re.DOTALL
        )
        # 添加 resizebox、scalebox 和 adjustbox 模式
        self.resizebox_pattern = re.compile(
            r'\\resizebox\{[^}]*\}(?:\{[^}]*\}|\!)\{.*?\\begin\{(tabular\*?|tabu|tabularx|tabulary)[^}]*\}.*?\\end\{\1\}.*?\}',
            re.DOTALL
        )
        self.scalebox_pattern = re.compile(
            r'\\scalebox\{[^}]*\}\{.*?\\begin\{(tabular\*?|tabu|tabularx|tabulary)[^}]*\}.*?\\end\{\1\}.*?\}',
            re.DOTALL
        )
        self.adjustbox_pattern = re.compile(
            r'(?:\\begin\{adjustbox\}\{[^}]*\}|\\adjustbox\{[^}]*\})',
            re.DOTALL
        )
    def _find_tabular_spans(self, table_content: str) -> List[Tuple[int, int, int, bool, bool, bool]]:
        """
        找到所有 tabular 环境的起始、结束位置和实际内容结束位置
        返回：[(start_pos, end_pos, content_end_pos, has_resizebox, has_scalebox, has_adjustbox), ...]
        content_end_pos 是 tabular 内容实际结束的位置（包括注释）
        has_resizebox 表示该 tabular 是否被 resizebox 包裹
        has_scalebox 表示该 tabular 是否被 scalebox 包裹
        has_adjustbox 表示该 tabular 是否被 adjustbox 包裹
        """
        spans = []
        
        # 首先找到所有 resizebox 包裹的 tabular
        for resize_match in self.resizebox_pattern.finditer(table_content):
            resize_start = resize_match.start()
            resize_end = resize_match.end()
            # 找到 resizebox 结束后的第一个换行符位置
            content_end = table_content.find('\n', resize_end)
            if content_end == -1:
                content_end = len(table_content)
            spans.append((resize_start, resize_end, content_end, True, False, False))
        
        # 然后找到所有 scalebox 包裹的 tabular
        for scale_match in self.scalebox_pattern.finditer(table_content):
            scale_start = scale_match.start()
            scale_end = scale_match.end()
            # 找到 scalebox 结束后的第一个换行符位置
            content_end = table_content.find('\n', scale_end)
            if content_end == -1:
                content_end = len(table_content)
            spans.append((scale_start, scale_end, content_end, False, True, False))
        
        # 然后找到所有 adjustbox 包裹的 tabular
        for adjust_match in self.adjustbox_pattern.finditer(table_content):
            adjust_start = adjust_match.start()
            adjust_end = adjust_match.end()
            # 找到 adjustbox 结束后的第一个换行符位置
            content_end = table_content.find('\n', adjust_end)
            if content_end == -1:
                content_end = len(table_content)
            spans.append((adjust_start, adjust_end, content_end, False, False, True))
        
        # 最后找到所有未被包裹的 tabular
        for match in self.tabular_pattern.finditer(table_content):
            start_pos = match.start()
            end_pos = match.end()
            
            # 检查这个 tabular 是否已经被处理过
            is_processed = any(
                (span_start <= start_pos <= span_end)
                for span_start, span_end, _, _, _, _ in spans
            )
            if is_processed:
                continue
                
            # 找到 tabular 结束后的第一个换行符位置
            content_end = table_content.find('\n', end_pos)
            if content_end == -1:
                content_end = len(table_content)
            spans.append((start_pos, end_pos, content_end, False, False, False))
        
        # 按起始位置排序
        spans.sort(key=lambda x: x[0])
        return spans

    def _process_caption(self, table_content: str) -> str:
        """在 caption 命令的左括号后插入 zlabel，并删除 \small 命令"""
        def replace_caption(match):
            caption_text = match.group(0)
            # 删除 \small 命令
            caption_text = re.sub(r'\\small\s*', '', caption_text)
            # 在左括号后插入 zlabel，同时处理 caption 和 mycaption
            if '\\mycaption{' in caption_text:
                return caption_text.replace(r'\mycaption{', r'\mycaption{\zlabel{table caption}')
            return caption_text.replace(r'\caption{', r'\caption{\zlabel{table caption}')
            
        # 使用 caption_pattern 查找并替换所有 caption
        return self.caption_pattern.sub(replace_caption, table_content)

    def _convert_wraptable(self, content: str) -> str:
        """Convert wraptable environments to regular table environments.
        Handles \begin{wraptable}{r}{0.4\textwidth} format.
        """
        def replace_wraptable(match):
            # Get the entire match
            full_match = match.group(0)
            # Replace the begin command
            content = re.sub(r'\\begin\{wraptable\}\{[^}]*\}\{[^}]*\}', r'\\begin{table}', full_match)
            # Replace the end command
            content = content.replace(r'\end{wraptable}', r'\end{table}')
            return content
            
        # Pattern to match wraptable with two required parameters
        pattern = r'\\begin\{wraptable\}\{[^}]*\}\{[^}]*\}.*?\\end\{wraptable\}'
        return re.sub(pattern, replace_wraptable, content, flags=re.DOTALL)

    def _remove_vspace(self, content: str) -> str:
        """Remove all \vspace commands from the content.
        If \vspace is followed by a newline, replace it with %, otherwise just remove it.
        """
        def replace_vspace(match):
            # Get the position right after the match
            end_pos = match.end()
            # Check if there's content after the match
            if end_pos < len(content) and content[end_pos:end_pos+1].strip():
                # If there's non-whitespace content immediately after, just remove the vspace
                return ''
            # If it's followed by newline or whitespace, replace with %
            return '%'
            
        # Match \vspace with optional * and optional [] parameters
        pattern = r'\\vspace\*?(?:\[[^]]*\])?\{[^}]*\}'
        return re.sub(pattern, replace_vspace, content)

    def _add_table_markers(self, table_content: str) -> str:
        """在表格环境的开始和结束位置添加标签
        
        Args:
            table_content: 表格内容
            
        Returns:
            添加标签后的表格内容
        """
        # 处理表格开始标记，在 begin 命令前添加 zlabel
        table_content = re.sub(
            r'(\s*)(\\begin\{table\*?\})',
            r'\n\\zlabel{table start}\n\2',
            table_content
        )
        
        # 处理表格结束标记，在 end 命令后添加 zlabel
        table_content = re.sub(
            r'(\\end\{table\*?\})(\s*)',
            r'\1\n\\zlabel{table end}\n',
            table_content
        )
        
        return table_content

    def _remove_size_commands(self, table_content: str) -> str:
        """删除表格中的大小调整命令
        
        处理以下命令：
        1. \resizebox{width}{height}{content} 或 \resizebox{width}!{content}
        2. \scalebox{scale}{content}
        3. \adjustbox{params}{content} 或 \begin{adjustbox}{params}content\end{adjustbox}
        
        Args:
            table_content: 表格内容
            
        Returns:
            处理后的表格内容
        """
        def find_matching_brace(text: str, start_pos: int) -> int:
            """找到匹配的右花括号位置，考虑嵌套情况"""
            count = 1
            pos = start_pos
            while count > 0 and pos < len(text):
                if text[pos] == '{':
                    count += 1
                elif text[pos] == '}':
                    count -= 1
                pos += 1
            return pos - 1 if count == 0 else -1

        def extract_content(command_match) -> str:
            """提取命令中的内容部分"""
            full_text = command_match.group(0)
            start_pos = command_match.start()
            
            # 找到最后一个左花括号的位置
            last_brace_start = full_text.rfind('{')
            if last_brace_start == -1:
                return full_text
                
            # 找到匹配的右花括号
            end_pos = find_matching_brace(table_content, start_pos + last_brace_start + 1)
            if end_pos == -1:
                return full_text
                
            # 提取花括号内的内容
            content_start = start_pos + last_brace_start + 1
            content_end = end_pos
            return table_content[content_start:content_end]

        # 处理 resizebox 命令
        # \resizebox{width}{height}{content} -> content
        # \resizebox{width}!{content} -> content
        while True:
            resize_match = re.search(r'\\resizebox\{[^}]*\}(?:\{[^}]*\}|\!)\{', table_content)
            if not resize_match:
                break
            content = extract_content(resize_match)
            if content == table_content:  # 防止无限循环
                break
            table_content = table_content[:resize_match.start()] + content + table_content[find_matching_brace(table_content, resize_match.end()) + 1:]

        # 处理 scalebox 命令
        # \scalebox{scale}{content} -> content
        while True:
            scale_match = re.search(r'\\scalebox\{[^}]*\}\{', table_content)
            if not scale_match:
                break
            content = extract_content(scale_match)
            if content == table_content:  # 防止无限循环
                break
            table_content = table_content[:scale_match.start()] + content + table_content[find_matching_brace(table_content, scale_match.end()) + 1:]

        # 处理 adjustbox 命令
        # \adjustbox{params}{content} -> content
        # \begin{adjustbox}{params}content\end{adjustbox} -> content
        while True:
            # 先尝试匹配 \adjustbox{params}{content} 格式
            adjust_match = re.search(r'\\adjustbox\{[^}]*\}\{', table_content)
            if adjust_match:
                content = extract_content(adjust_match)
                if content == table_content:  # 防止无限循环
                    break
                table_content = table_content[:adjust_match.start()] + content + table_content[find_matching_brace(table_content, adjust_match.end()) + 1:]
                continue

            # 再尝试匹配 \begin{adjustbox}{params}content\end{adjustbox} 格式
            adjust_env_match = re.search(r'\\begin\{adjustbox\}\{[^}]*\}', table_content)
            if not adjust_env_match:
                break
            # 找到对应的 \end{adjustbox}
            end_pos = table_content.find(r'\end{adjustbox}', adjust_env_match.end())
            if end_pos == -1:
                break
            # 提取 adjustbox 中的内容
            content = table_content[adjust_env_match.end():end_pos].strip()
            table_content = table_content[:adjust_env_match.start()] + content + table_content[end_pos + len(r'\end{adjustbox}'):]
            
        return table_content

    def insert_markers(self, content: str) -> str:
        # First convert wraptable to table
        content = self._convert_wraptable(content)
        # Then remove all vspace commands
        content = self._remove_vspace(content)
        
        modified_content = content
        
        # 从后向前处理所有表格
        for match in reversed(list(self.table_pattern.finditer(content))):
            table_content = match.group(0)
            table_start = match.start()
            
            # 删除大小调整命令
            # table_content = self._remove_size_commands(table_content)
            
            # 处理 caption
            table_content = self._process_caption(table_content)
            # table_content = self._add_table_markers(table_content)
            
            # 为没有tabular的表格添加fbox
            # table_content, added_fbox = self._add_fbox_for_non_tabular_table(table_content)
            
            table_content = self._remove_size_commands(table_content) 
            # if not added_fbox else table_content

            # 更新原始内容
            modified_content = (
                modified_content[:table_start] +
                table_content +
                modified_content[match.end():]
            )
        
        # 清理多余的空行（超过两个连续换行符的情况）
        modified_content = re.sub(r'\n{3,}', r'\n\n', modified_content)
        
        return modified_content

def process_file(input_file: str, output_file: Optional[str] = None) -> str:
    """Process a LaTeX file and insert table markers"""
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        marker = LatexTableMarker()
        marked_content = marker.insert_markers(content)
        
        if output_file:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(marked_content)
            print(f"Marked content saved to: {output_file}")
        
        return marked_content
        
    except Exception as e:
        print(f"Error processing file: {str(e)}")
        return None

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Insert fbox markers into LaTeX tables')
    parser.add_argument('input_file', help='Input LaTeX file')
    parser.add_argument('--output-file', help='Output file (optional)')
    
    args = parser.parse_args()
    
    result = process_file(args.input_file, args.output_file)
    return 0 if result is not None else 1

if __name__ == "__main__":
    main() 