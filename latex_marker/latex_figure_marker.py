"""Insert layout markers into LaTeX figure environments.

Author: Feijiang Han
Copyright (c) 2026
"""

import re
from pathlib import Path
from typing import List, Tuple, Optional
from dataclasses import dataclass

@dataclass
class FigureMatch:
    """Store information about a matched figure"""
    start: int
    end: int
    content: str
    is_double_column: bool  # True for textwidth/linewidth or figure*
    has_subfigures: bool
    caption_pos: Optional[Tuple[int, int]] = None

class LatexFigureMarker:
    """Insert fbox markers into LaTeX figures"""
    
    def __init__(self):
        # 简化 figure 环境的匹配模式
        self.figure_pattern = re.compile(
            r'\\begin\{(figure\*?|wrapfigure)\}.*?\\end\{figure\*?\}',
            re.DOTALL
        )        
        # 修改 caption 模式以区分主 caption 和子图 caption，同时支持 mycaption
        self.main_caption_pattern = re.compile(
            r'\\(?:caption|mycaption)\{(?!.*\\end\{subfigure\})',  # 不在 subfigure 环境内的 caption
            re.DOTALL
        )
        self.subfig_caption_pattern = re.compile(
            r'\\begin\{subfigure\}.*?\\(?:caption|mycaption)\{.*?\\end\{subfigure\}',
            re.DOTALL
        )
        
        # 其他模式保持不变
        self.center_pattern = re.compile(r'(\\begin\{center\}|\\centering)', re.DOTALL)
        self.graphics_pattern = re.compile(r'\\includegraphics[^}]*\}[^\n]*')
        
        # 添加 BVerbatim 环境的模式
        self.bverbatim_pattern = re.compile(r'\\begin\{BVerbatim\}.*?\\end\{BVerbatim\}', re.DOTALL)
        
        # 添加 resizebox 和 scalebox 环境的模式
        self.resizebox_pattern = re.compile(r'\\resizebox\{[^}]*\}\{[^}]*\}\{.*?\}', re.DOTALL)
        self.scalebox_pattern = re.compile(r'\\scalebox\{[^}]*\}\{.*?\}', re.DOTALL)

    def _find_positions(self, figure_content: str) -> Tuple[int, int, int, List[int]]:
        """
        找到 figure 环境中的关键位置：
        - figure 环境开始后的第一个非空位置
        - main caption 的位置
        - 最后一个内容的位置
        - 所有 includegraphics 命令的位置
        """
        # 找到 figure 环境开始后的第一个非空位置
        figure_start_pos = 0
        for match in self.center_pattern.finditer(figure_content):
            if match.start() > figure_start_pos:
                figure_start_pos = match.end()
        
        # 找到 main caption 的位置
        main_caption_pos = -1
        for match in self.main_caption_pattern.finditer(figure_content):
            main_caption_pos = match.start()
            
        # 找到最后一个内容的位置
        last_content_pos = main_caption_pos if main_caption_pos != -1 else len(figure_content)
        
        # 找到所有 includegraphics 命令的位置
        graphics_positions = []
        for match in self.graphics_pattern.finditer(figure_content):
            graphics_positions.append(match.start())
            
        return figure_start_pos, main_caption_pos, last_content_pos, graphics_positions

    def _process_caption(self, figure_content: str) -> str:
        """在 caption 命令的左括号后插入 zlabel，并删除 \small 命令"""
        def replace_main_caption(match):
            caption_text = match.group(0)
            # 删除 \small 命令
            caption_text = re.sub(r'\\small\s*', '', caption_text)
            # 在左括号后插入 zlabel，同时处理 caption 和 mycaption
            if '\\mycaption{' in caption_text:
                return caption_text.replace(r'\mycaption{', r'\mycaption{\zlabel{figure caption}')
            return caption_text.replace(r'\caption{', r'\caption{\zlabel{figure caption}')
            
        # 使用 caption_pattern 查找并替换所有 caption
        return self.main_caption_pattern.sub(replace_main_caption, figure_content)

    def _process_bverbatim(self, figure_content: str) -> str:
        """处理 BVerbatim 环境，将 fbox 放在 BVerbatim 内部"""
        def process_bverbatim_match(match):
            bverbatim_content = match.group(0)
            # 找到 BVerbatim 环境的开始和结束位置
            begin_pos = bverbatim_content.find('\\begin{BVerbatim}')
            end_pos = bverbatim_content.find('\\end{BVerbatim}')
            
            if begin_pos != -1 and end_pos != -1:
                # 找到 BVerbatim 选项行的结束位置
                option_end = bverbatim_content.find('\n', begin_pos)
                if option_end != -1:
                    # 在选项行的下一行开始处插入 fbox
                    return (
                        bverbatim_content[:option_end + 1] +  # 包含换行符
                        "\\fbox{\n" +
                        bverbatim_content[option_end + 1:end_pos] +
                        "}" +
                        bverbatim_content[end_pos:]
                    )
            return bverbatim_content

        return self.bverbatim_pattern.sub(process_bverbatim_match, figure_content)

    def _process_resizebox(self, figure_content: str) -> str:
        """处理 resizebox 和 scalebox 环境，确保 fbox 在它们外面"""
        def process_box_match(match):
            box_content = match.group(0)
            # 找到内容的开始和结束位置
            if '\\resizebox' in box_content:
                # 对于 resizebox，找到第三个左括号后的内容
                begin_pos = box_content.find('{', box_content.find('{', box_content.find('{') + 1) + 1) + 1
            else:
                # 对于 scalebox，找到第二个左括号后的内容
                begin_pos = box_content.find('{', box_content.find('{') + 1) + 1
            
            end_pos = box_content.rfind('}')
            
            if begin_pos > 0 and end_pos > begin_pos:
                # 在内容中插入 fbox
                return (
                    box_content[:begin_pos] +
                    "\\fbox{\n" +
                    box_content[begin_pos:end_pos] +
                    "}" +
                    box_content[end_pos:]
                )
            return box_content

        # 先处理 resizebox
        content = self.resizebox_pattern.sub(process_box_match, figure_content)
        # 再处理 scalebox
        return self.scalebox_pattern.sub(process_box_match, content)

    def _convert_wrapfigure(self, content: str) -> str:
        """Convert wrapfigure environments to regular figure environments.
        Handles both \begin{wrapfigure}{r}{0.4\textwidth} and \begin{wrapfigure}[12]{r}{0.4\textwidth} formats.
        """
        def replace_wrapfigure(match):
            # Get the entire match
            full_match = match.group(0)
            # Replace the begin command
            content = re.sub(r'\\begin\{wrapfigure\}(?:\[\d+\])?\{[^}]*\}\{[^}]*\}', r'\\begin{figure}', full_match)
            # Replace the end command
            content = content.replace(r'\end{wrapfigure}', r'\end{figure}')
            return content
            
        # Pattern to match wrapfigure with optional parameter and two required parameters
        pattern = r'\\begin\{wrapfigure\}(?:\[\d+\])?\{[^}]*\}\{[^}]*\}.*?\\end\{wrapfigure\}'
        return re.sub(pattern, replace_wrapfigure, content, flags=re.DOTALL)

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

    def _find_closing_brace_position(self, content: str, start_pos: int) -> int:
        """找到合适的位置插入 \fbox 的右括号，优先选择前一个 } 后面"""
        # 从当前位置向前查找最后一个 }
        last_brace_pos = content.rfind('}', 0, start_pos)
        if last_brace_pos != -1:
            # 检查这个 } 后面是否有换行符
            next_char_pos = last_brace_pos + 1
            if next_char_pos < len(content) and content[next_char_pos] == '\n':
                return next_char_pos
            return last_brace_pos + 1
        return start_pos

    def _add_figure_markers(self, figure_content: str) -> str:
        """在图片环境的开始和结束位置添加标签
        
        Args:
            figure_content: 图片内容
            
        Returns:
            添加标签后的图片内容
        """
        # 处理图片开始标记，在 begin 命令前添加 zlabel
        figure_content = re.sub(
            r'(\\begin\{figure\*?\})',
            r'\\zlabel{figure start}\1',
            figure_content
        )
        
        # 处理图片结束标记，在 end 命令后添加 zlabel
        figure_content = re.sub(
            r'(\\end\{figure\*?\})',
            r'\1\\zlabel{figure end}',
            figure_content
        )
        
        return figure_content

    def _remove_scale_parameter(self, figure_content: str) -> str:
        """从 includegraphics 命令中删除 scale 参数
        
        Args:
            figure_content: 图片内容
            
        Returns:
            处理后的图片内容
        """
        def replace_includegraphics(match):
            options = match.group(1) if match.group(1) else ''
            filename = match.group(2)
            
            if options:
                # 分割所有参数
                params = [p.strip() for p in options[1:-1].split(',') if p.strip()]
                # 过滤掉包含 scale 的参数
                params = [p for p in params if not p.startswith('scale=')]
                # 重建选项字符串
                if params:
                    options = '[' + ','.join(params) + ']'
                else:
                    options = ''
                    
            return f'\\includegraphics{options}{{{filename}}}'
            
        # 匹配 includegraphics 命令及其参数
        pattern = r'\\includegraphics(\[.*?\])?\{([^}]*)\}'
        return re.sub(pattern, replace_includegraphics, figure_content)

    def insert_markers(self, content: str) -> str:
        # First convert wrapfigure to figure
        content = self._convert_wrapfigure(content)
        # Then remove all vspace commands
        content = self._remove_vspace(content)
        
        modified_content = content
        
        # 从后向前处理所有图片
        for match in reversed(list(self.figure_pattern.finditer(content))):
            figure_content = match.group(0)
            figure_start = match.start()
            
            # 在begin和end命令前后添加换行符
            figure_content = re.sub(r'(\\begin\{figure\*?\})', r'\n\1\n', figure_content)
            figure_content = re.sub(r'(\\end\{figure\*?\})', r'\n\1\n', figure_content)
            
            # 处理 caption
            figure_content = self._process_caption(figure_content)
            
            # 处理 BVerbatim 环境
            figure_content = self._process_bverbatim(figure_content)
            
            # 处理 resizebox 和 scalebox
            # figure_content = self._process_resizebox(figure_content)
            
            # 删除 scale 参数
            # figure_content = self._remove_scale_parameter(figure_content)
            
            # 为没有includegraphics的图片添加fbox
            # figure_content, added_fbox = self._add_fbox_for_non_graphics_figure(figure_content)

            figure_content = self._remove_scale_parameter(figure_content)
            #  if not added_fbox else figure_content
            
            # 更新原始内容
            modified_content = modified_content[:figure_start] + figure_content + modified_content[match.end():]
            
        return modified_content

def process_file(input_file: str, output_file: Optional[str] = None) -> str:
    """Process a LaTeX file and insert figure markers"""
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        marker = LatexFigureMarker()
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
    
    parser = argparse.ArgumentParser(description='Insert fbox markers into LaTeX figures')
    parser.add_argument('input_file', help='Input LaTeX file')
    parser.add_argument('--output-file', help='Output file (optional)')
    
    args = parser.parse_args()
    
    result = process_file(args.input_file, args.output_file)
    return 0 if result is not None else 1

if __name__ == "__main__":
    exit(main()) 