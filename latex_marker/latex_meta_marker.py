"""Insert layout markers into LaTeX meta elements (title, abstract, etc.).

Author: Feijiang Han
Copyright (c) 2026
"""

import re
from pathlib import Path
from typing import List, Tuple, Optional
from dataclasses import dataclass

@dataclass
class MetaMatch:
    """Store information about a matched meta command"""
    start: int
    end: int
    content: str
    type: str  # 'title', 'author', 'abstract', 'footnote' 或 'reference'

class LatexMetaMarker:
    """Insert position markers into LaTeX title, author, abstract, footnote and reference commands"""
    
    def __init__(self):
        # 匹配 title、author、abstract、footnote 和 reference 命令
        self.meta_patterns = {
            'title': r'\\title\{',
            'author': r'\\author\{',
            'abstract': r'\\begin\{abstract\}',
            'footnote': r'\\footnote\{',
            'reference': r'\\bibliography\{',  # 添加 reference 模式
            'affiliations': r'\\affiliations\{',  # 添加 affiliations 模式
        }
        
        # 编译模式
        self.compiled_patterns = {
            type_: re.compile(pattern) for type_, pattern in self.meta_patterns.items()
        }

    def _find_meta_spans(self, content: str, type_: str) -> list:
        """
        返回所有 (start, end, content) 元组，end为匹配到的最后一个}或\end{abstract}
        处理嵌套的大括号和abstract环境
        """
        pattern = self.compiled_patterns[type_]
        spans = []
        
        if type_ == 'abstract':
            # 处理 abstract 环境
            for m in pattern.finditer(content):
                start = m.start()
                # 找到对应的 \end{abstract}
                end_pattern = r'\\end\{abstract\}'
                end_match = re.search(end_pattern, content[m.end():])
                if end_match:
                    end = m.end() + end_match.end()
                    abstract_content = content[m.end():m.end() + end_match.start()]
                    spans.append((start, end, abstract_content))
        else:
            # 处理其他命令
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
                    meta_content = content[brace_start:i-1]
                    spans.append((start, end, meta_content))
        return spans

    def _remove_vspace(self, content: str) -> str:
        """
        删除所有形式的 \vspace 命令，包括:
        1. \vspace{...}
        2. \vspace*{...}
        3. \vspace[...]{...}
        """
        # 匹配 \vspace 命令的正则表达式
        # \vspace 后面可能跟着 * 
        # 然后可能有可选参数 [...]
        # 最后必须有必选参数 {...}
        pattern = r'\\vspace\*?(?:\[[^]]*\])?\{[^}]*\}'
        return re.sub(pattern, '', content)

    def _remove_affiliations(self, content: str) -> str:
        """删除所有 \affiliations{...} 命令"""
        # 找到所有 affiliations 命令的位置
        spans = self._find_meta_spans(content, 'affiliations')
        
        # 从后往前删除，避免位置错乱
        for start, end, _ in reversed(spans):
            content = content[:start] + content[end:]
            
        return content

    def _process_title_content(self, content: str) -> str:
        """处理 title 内容：添加 fbox 和 zlabel，删除换行命令和 vspace"""
        # 移除开头和结尾的空白
        content = content.strip()
        
        # 删除 \vspace 命令
        content = self._remove_vspace(content)
        
        # 如果内容已经包含 fbox，直接返回
        if r'\fbox{' in content:
            return content
            
        # 删除换行命令 \\，并替换为空格
        content = re.sub(r'\\\\(?!\[)', ' ', content)
        # 删除多余的空格
        content = re.sub(r'\s+', ' ', content).strip()
            
        # 构造新的 title 内容
        new_content = f"\\vbox{{\\fbox{{\n\\zlabel{{title}}\n{content}\n}}}}"
        return new_content

    def _process_author_content(self, content: str) -> str:
        """处理作者相关内容，直接返回完整的替换字符串"""
        # 直接返回完整的替换内容
        return '\\author{\\fbox{ \\zlabel{author} \\begin{minipage}{\\textwidth} First Author\\textsuperscript{1}, Second Author\\textsuperscript{2}, Third Author\\textsuperscript{3},\\\\ Fourth Author\\textsuperscript{3}, Fifth Author\\textsuperscript{3}, Sixth Author\\textsuperscript{1}, Seventh Author\\textsuperscript{2} \\\\ \\textsuperscript{1}Institution One \\\\ \\textsuperscript{2}Institution Two \\\\ \\textsuperscript{3}Institution Three \\\\ author1@institution1.edu, \\{author2, author7\\}@institution2.edu, \\\\ \\{author3, author4, author5\\}@institution3.edu, author6@institution1.edu \\end{minipage} }}'

    def _process_abstract_content(self, content: str) -> str:
        """处理 abstract 内容：添加 framed 环境和 zlabel，保留 abstract 环境，删除 vspace"""
        # 移除开头和结尾的空白
        content = content.strip()
        
        # 删除 \vspace 命令
        content = self._remove_vspace(content)
        
        # 如果内容已经包含 framed 环境，直接返回
        if r'\begin{framed}' in content:
            return content
            
        # 如果内容已经包含 zlabel，确保它在 framed 环境内
        if r'\zlabel{abstract}' in content:
            # 移除现有的 zlabel
            content = content.replace(r'\zlabel{abstract}', '').strip()
            # 在 framed 环境内添加 zlabel 和 abstract 环境
            new_content = (
                f"\\begin{{framed}}\n"
                f"\\zlabel{{abstract}}\n"
                f"\\begin{{abstract}}\n"
                f"{content}\n"
                f"\\end{{abstract}}\n"
                f"\\end{{framed}}"
            )
        else:
            # 添加 framed 环境、zlabel 和 abstract 环境
            new_content = (
                f"\\begin{{framed}}\n"
                f"\\zlabel{{abstract}}\n"
                f"\\begin{{abstract}}\n"
                f"{content}\n"
                f"\\end{{abstract}}\n"
                f"\\end{{framed}}"
            )
            
        return new_content

    def _process_footnote_content(self, content: str) -> str:
        """处理 footnote 内容：添加 fbox 和 zlabel，删除 vspace"""
        # 移除开头和结尾的空白
        content = content.strip()
        
        # 删除 \vspace 命令
        content = self._remove_vspace(content)
        
        # 如果内容已经包含 fbox 和 zlabel，直接返回
        if r'\fbox{' in content and r'\zlabel{footnote}' in content:
            return content
            
        # 如果内容已经包含 fbox 但没有 zlabel，添加 zlabel
        if r'\fbox{' in content:
            # 找到 fbox 开始的位置
            fbox_start = content.find(r'\fbox{')
            # 在 fbox 开始后添加 zlabel
            new_content = (
                content[:fbox_start + 6] +  # \fbox{ 的长度是 6
                f"\n\\zlabel{{footnote}}\n" +
                content[fbox_start + 6:]
            )
        else:
            # 添加 fbox 和 zlabel
            new_content = f"\\fbox{{\\zlabel{{footnote}}{content}}}"
            
        return new_content

    def _process_reference_content(self, content: str) -> str:
        """处理 reference 内容：添加 zsavepos 标记，并在 bibliographystyle 前添加换行"""
        # 移除开头和结尾的空白
        content = content.strip()
        
        # 如果内容已经包含 zsavepos，直接返回
        if r'\zsavepos{reference-start}' in content:
            return content
            
        # 添加 zsavepos 标记
        new_content = (
            f"\\zsavepos{{reference-start}}\n"
            f"\\bibliography{{{content}}}\n"
            f"\\zsavepos{{reference-end}}"
        )
        return new_content

    def insert_markers(self, content: str) -> str:
        """处理所有 meta 命令"""
        modified_content = content

        # 首先删除所有 affiliations
        modified_content = self._remove_affiliations(modified_content)

        # 在处理其他命令之前，先处理 bibliographystyle
        modified_content = re.sub(r'(\\bibliographystyle\{[^}]+\})', r'\n\1', modified_content)

        # 依次处理 title、author、abstract、footnote 和 reference
        for type_ in ['title', 'author', 'abstract', 'footnote']:
            spans = self._find_meta_spans(modified_content, type_)
            # 从后往前替换，避免位置错乱
            for start, end, meta_content in reversed(spans):
                if type_ == 'title':
                    new_content = self._process_title_content(meta_content)
                elif type_ == 'author':
                    # new_content = self._process_author_content(meta_content)
                    new_content = meta_content
                elif type_ == 'abstract':
                    new_content = self._process_abstract_content(meta_content)
                elif type_ == 'reference':
                    # new_content = self._process_reference_content(meta_content)
                    pass
                else:  # footnote
                    new_content = self._process_footnote_content(meta_content)
                
                if type_ == 'abstract':
                    # 对于 abstract，直接使用处理后的内容（已经包含 framed 和 abstract 环境）
                    new_command = new_content
                elif type_ == 'reference':
                    # 对于 reference，直接使用处理后的内容（已经包含完整的命令）
                    new_command = new_content
                else:
                    # 对于其他命令，使用普通命令格式
                    new_command = f"\\{type_}{{{new_content}}}"
                    
                modified_content = modified_content[:start] + new_command + modified_content[end:]

        return modified_content

def process_file(input_file: str, output_file: Optional[str] = None) -> str:
    """Process a LaTeX file and modify meta commands"""
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        marker = LatexMetaMarker()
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
    
    parser = argparse.ArgumentParser(description='Modify LaTeX meta commands')
    parser.add_argument('input_file', help='Input LaTeX file')
    parser.add_argument('--output-file', help='Output file (optional)')
    
    args = parser.parse_args()
    
    result = process_file(args.input_file, args.output_file)
    return 0 if result is not None else 1

if __name__ == "__main__":
    main() 