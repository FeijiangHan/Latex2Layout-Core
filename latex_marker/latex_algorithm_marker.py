"""Insert layout markers into LaTeX algorithm environments.

Author: Feijiang Han
Copyright (c) 2026
"""

import re
from pathlib import Path
from typing import List, Tuple, Optional
from dataclasses import dataclass

class LatexAlgorithmMarker:
    """Insert position markers into LaTeX algorithm environments"""
    
    def __init__(self):
        # 匹配 algorithm 环境的开始
        self.algorithm_start_pattern = r'\\begin\{algorithm\}'
        # 匹配 algorithmic 环境的开始
        self.algorithmic_start_pattern = r'\\begin\{algorithmic\}(?:\[1\])?'
        # 匹配 caption
        self.caption_pattern = r'\\caption\{([^}]+)\}'
        
    def _process_algorithm_content(self, content: str) -> str:
        """处理单个 algorithm 环境的内容"""
        # 首先处理 caption
        def replace_caption(match):
            caption_content = match.group(1)
            return f"\\caption{{\\zlabel{{algorithm caption}}{caption_content}}}"
            
        content = re.sub(self.caption_pattern, replace_caption, content)
        
        # 检查是否存在 algorithmic 环境
        has_algorithmic = bool(re.search(self.algorithmic_start_pattern, content))
        
        if has_algorithmic:
            # 处理 algorithmic 环境
            def wrap_algorithmic(match):
                return "\\fbox{\\vbox{\\zlabel{algorithm}" + match.group(0)
                
            content = re.sub(self.algorithmic_start_pattern, wrap_algorithmic, content)
            # 在 algorithmic 环境结束前添加结束括号
            content = content.replace("\\end{algorithmic}", "\\end{algorithmic}}}")
        else:
            # 如果没有 algorithmic 环境，在 caption 之后和 end{algorithm} 之前插入标记
            # 找到 caption 的结束位置
            caption_match = re.search(self.caption_pattern, content)
            if caption_match:
                # 找到caption所在行的结束位置
                lines = content.split('\n')
                caption_line_index = -1
                for i, line in enumerate(lines):
                    if '\\caption{' in line:
                        caption_line_index = i
                        # 确保找到完整的caption（处理跨行情况）
                        while '}' not in line and i < len(lines) - 1:
                            i += 1
                            line += '\n' + lines[i]
                        break
                
                if caption_line_index >= 0:
                    # 在caption的下一行插入标记
                    lines.insert(caption_line_index + 1, "\\fbox{\\vbox{\\zlabel{algorithm}")
                    # 在end{algorithm}之前插入结束标记
                    end_index = -1
                    for i, line in enumerate(lines):
                        if '\\end{algorithm}' in line:
                            end_index = i
                            break
                    if end_index >= 0:
                        lines.insert(end_index, "}}")
                    content = '\n'.join(lines)
        
        return content
        
    def insert_markers(self, content: str) -> str:
        """处理所有 algorithm 环境"""
        # 使用正则表达式匹配 algorithm 环境
        pattern = r'(\\begin\{algorithm\}.*?\\end\{algorithm\})'
        
        def process_match(match):
            algorithm_content = match.group(1)
            return self._process_algorithm_content(algorithm_content)
            
        # 处理所有匹配到的 algorithm 环境
        return re.sub(pattern, process_match, content, flags=re.DOTALL) 