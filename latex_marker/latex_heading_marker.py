"""Insert layout markers into LaTeX heading commands.

Author: Feijiang Han
Copyright (c) 2026
"""

import re
from pathlib import Path
from typing import List, Tuple, Optional
from dataclasses import dataclass

@dataclass
class HeadingMatch:
    """Store information about a matched heading"""
    start: int
    end: int
    content: str
    level: str  # 'section', 'subsection', etc.

class LatexHeadingMarker:
    """Insert position markers into LaTeX headings"""
    
    def __init__(self):
        # Only match section, subsection, subsubsection
        self.heading_patterns = {
            'section': r'\\section\*?\s*\{([^}]*)\}',
            'subsection': r'\\subsection\*?\s*\{([^}]*)\}',
            'subsubsection': r'\\subsubsection\*?\s*\{([^}]*)\}',
        }
        
        # Compile patterns
        self.compiled_patterns = {
            level: re.compile(pattern) for level, pattern in self.heading_patterns.items()
        }
        
        # 为每个级别维护独立的计数器
        self.counters = {
            'section': 1,
            'subsection': 1,
            'subsubsection': 1
        }

    def _find_heading_spans(self, content: str, level: str) -> list:
        """
        返回所有 (start, end, title) 元组，end为匹配到的最后一个}
        """
        pattern = re.compile(rf'\\{level}\*?\s*\{{')  # 添加 \s* 匹配可能的空格
        spans = []
        for m in pattern.finditer(content):
            start = m.start()
            brace_start = m.end()  # '{'后第一个字符
            # 手动扫描匹配大括号
            count = 1
            i = brace_start
            while i < len(content) and count > 0:
                if content[i] == '{':
                    count += 1
                elif content[i] == '}':
                    count -= 1
                i += 1
            if count == 0:
                end = i  # end指向最后一个}
                title = content[brace_start:i-1]
                spans.append((start, end, title))
        return spans

    def _get_section_number(self, level: str) -> str:
        """根据标题级别生成对应的序号"""
        if level == 'section':
            number = f"{self.counters['section']}"
            self.counters['section'] += 1
            # 重置下级计数器
            self.counters['subsection'] = 1
            self.counters['subsubsection'] = 1
        elif level == 'subsection':
            number = f"{self.counters['section']-1}.{self.counters['subsection']}"
            self.counters['subsection'] += 1
            # 重置下级计数器
            self.counters['subsubsection'] = 1
        else:  # subsubsection
            number = f"{self.counters['section']-1}.{self.counters['subsection']-1}.{self.counters['subsubsection']}"
            self.counters['subsubsection'] += 1
        return number

    def _process_heading_content(self, match: re.Match, level: str) -> str:
        """处理标题内容：强制用*，添加序号、fbox和zlabel"""
        title = match.group(1)    # 标题文本

        # 强制使用带星号的命令
        base_command = f"\\{level}*"

        # 获取序号
        section_number = self._get_section_number(level)
        # 构造新标题内容
        new_title = f"\\n\\fbox{{\\zlabel{{heading}} {section_number}. {title}}}\\n"

        # 构造新命令
        new_command = f"{base_command}{{{new_title}}}"

        return new_command

    def _find_headings(self, content: str) -> List[HeadingMatch]:
        """Find all headings in the content"""
        headings = []
        
        for level, pattern in self.compiled_patterns.items():
            for match in pattern.finditer(content):
                headings.append(HeadingMatch(
                    start=match.start(),
                    end=match.end(),
                    content=match.group(0),
                    level=level
                ))
        
        # Sort headings by position
        headings.sort(key=lambda x: x.start)
        return headings

    def _find_previous_end_environment(self, content: str, start_pos: int) -> bool:
        """检查前面最近的元素是否是 figure/table 的结束标记
        
        Args:
            content: 文本内容
            start_pos: 当前位置
            
        Returns:
            bool: 如果前面是 figure/table 结束标记返回 True，否则返回 False
        """
        # 获取前面的内容
        previous_content = content[:start_pos].rstrip()
        if not previous_content:
            return False
        
        # 查找最后一个非空行
        last_line = previous_content.split('\n')[-1].strip()
        
        # 检查是否是 figure 或 table 的结束标记
        end_patterns = [
            r'\\end\{figure\*?\}',
            r'\\end\{table\*?\}'
        ]
        
        for pattern in end_patterns:
            if re.match(pattern, last_line):
                return True
            
        return False

    # def _generate_markers(self, heading: HeadingMatch) -> List[Tuple[int, str]]:
    #     """为每个 heading 生成包裹 marker"""
    #     markers = []
    #     # 在 heading 前插入 \fbox{\vbox{ 和 \zlabel
    #     markers.append((heading.start, '\\fbox{\n\\zlabel{heading}\n'))
    #     # 在 heading 后插入 }}
    #     markers.append((heading.end, '}'))
    #     return markers

    def insert_markers(self, content: str) -> str:
        """Process all headings in the content"""
        # 重置所有计数器
        self.counters = {
            'section': 1,
            'subsection': 1,
            'subsubsection': 1
        }

        # 首先找到所有标题并计算总数
        section_count = len(re.findall(r'\\section\*?\{', content))
        self.counters['section'] = section_count

        modified_content = content

        # 依次处理 section, subsection, subsubsection
        for level in ['section', 'subsection', 'subsubsection']:
            spans = self._find_heading_spans(modified_content, level)
            # 从后往前替换，避免位置错乱
            for start, end, title in reversed(spans):
                if level == 'section':
                    number = str(self.counters['section'])
                    self.counters['section'] -= 1
                elif level == 'subsection':
                    number = f"{self.counters['section']+1}.{self.counters['subsection']}"
                    self.counters['subsection'] += 1
                else:  # subsubsection
                    number = f"{self.counters['section']+1}.{self.counters['subsection']-1}.{self.counters['subsubsection']}"
                    self.counters['subsubsection'] += 1

                new_title = f"\\fbox{{\\zlabel{{heading}} {number}. {title}}}"
                new_command = f"\\{level}*{{{new_title}}}"
                modified_content = modified_content[:start] + new_command + modified_content[end:]

                # 如果是 section，重置下级计数器
                if level == 'section':
                    self.counters['subsection'] = 1
                    self.counters['subsubsection'] = 1
                # 如果是 subsection，重置下级计数器
                elif level == 'subsection':
                    self.counters['subsubsection'] = 1

        return modified_content

def process_file(input_file: str, output_file: Optional[str] = None) -> str:
    """Process a LaTeX file and modify headings"""
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        marker = LatexHeadingMarker()
        marked_content = marker.insert_markers(content)
        
        if output_file:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(marked_content)
            print(f"Modified content saved to: {output_file}")
        
        return marked_content
        
    except Exception as e:
        print(f"Error processing file: {str(e)}")
        return None

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Modify LaTeX headings')
    parser.add_argument('input_file', help='Input LaTeX file')
    parser.add_argument('--output-file', help='Output file (optional)')
    
    args = parser.parse_args()
    
    result = process_file(args.input_file, args.output_file)
    return 0 if result is not None else 1

if __name__ == "__main__":
    main() 